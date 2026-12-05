"""Result list with 10 000 hits: scrolling stays fast and pages load only when shown (M5-T03)."""

from __future__ import annotations

import time

import pytest
from PySide6.QtCore import QModelIndex
from PySide6.QtWidgets import QListView
from pytestqt.qtbot import QtBot

from docsearch.gui.viewmodels.result_model import MAX_CACHED_PAGES, PAGE_SIZE, ResultModel
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.result_list import ResultListModel
from tests.gui.search_fakes import english_catalog, make_hit

pytestmark = pytest.mark.gui

TOTAL = 10_000
FETCH_STEPS = 200
TIME_LIMIT_SECONDS = 1.0


class PagedSource:
    """Answers every page request at once and counts them."""

    def __init__(self) -> None:
        self.model: ResultModel | None = None
        self.pages_asked: list[int] = []

    def __call__(self, generation: int, page: int) -> None:
        assert self.model is not None
        self.pages_asked.append(page)
        first = (page - 1) * PAGE_SIZE
        count = min(PAGE_SIZE, TOTAL - first)
        hits = [make_hit(first + offset + 1) for offset in range(count)]
        self.model.supply(generation, page, hits)


def _view(qtbot: QtBot) -> tuple[QListView, ResultListModel, PagedSource]:
    source = PagedSource()
    results = ResultModel(source)
    source.model = results
    results.reset(TOTAL)
    list_model = ResultListModel(results)
    view = QListView()
    qtbot.addWidget(view)
    view.setUniformItemSizes(True)
    view.setModel(list_model)
    view.setItemDelegate(HitDelegate(list_model, english_catalog()))
    view.resize(480, 320)
    view.show()
    return view, list_model, source


def test_row_count_is_the_full_total_and_loads_no_page(qtbot: QtBot) -> None:
    _view_widget, list_model, source = _view(qtbot)

    assert list_model.rowCount() == TOTAL
    assert source.pages_asked == []


def test_scroll_to_bottom_and_two_hundred_fetch_steps_take_under_a_second(qtbot: QtBot) -> None:
    view, list_model, _source = _view(qtbot)
    qtbot.waitExposed(view)

    started = time.perf_counter()
    view.scrollToBottom()
    view.grab()
    for _step in range(FETCH_STEPS):
        list_model.fetchMore(QModelIndex())
    elapsed = time.perf_counter() - started

    assert elapsed < TIME_LIMIT_SECONDS, f"scroll took {elapsed:.3f} s"
    assert list_model.rowCount() == TOTAL


def test_only_the_visible_pages_are_loaded_not_all_hundred(qtbot: QtBot) -> None:
    view, _list_model, source = _view(qtbot)
    qtbot.waitExposed(view)

    view.grab()
    view.scrollToBottom()
    view.grab()

    total_pages = TOTAL // PAGE_SIZE
    assert source.pages_asked, "the bottom rows must have been loaded"
    assert len(set(source.pages_asked)) < total_pages // 2
    assert max(source.pages_asked) == total_pages
    assert len(source.pages_asked) <= MAX_CACHED_PAGES
