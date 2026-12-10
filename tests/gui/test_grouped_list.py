"""Grouped result list, offscreen (M8-T12): file rows, sub-rows, arrow and keys, the toggle, the
remembered choice, the summary, and scrolling through 10 000 file groups.

The fake service answers with fictional files (``Contracts/file-N.pdf``); nothing reads an index.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QModelIndex, QPoint, Qt
from PySide6.QtTest import QTest
from pytestqt.qtbot import QtBot

from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.gui.container import group_preference_saver
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.result_model import MAX_CACHED_PAGES, PAGE_SIZE, ResultModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.result_list import EXPANDED_ROLE, ResultListModel, RowKind
from docsearch.gui.widgets.result_list_view import ResultListView
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.daemon import DaemonState
from docsearch.services.search import FileSearchResult
from docsearch.services.status import StatusService
from tests.gui.search_fakes import (
    FICTIONAL_FOLDER,
    FakeSearchService,
    FakeStatusSource,
    SearchCall,
    english_catalog,
    make_hit,
    sync_runner,
)

pytestmark = pytest.mark.gui

UNITS = (25, 27)  # every fictional file has two hits, on pages 25 and 27
TOTAL_FILES = 10_000
FETCH_STEPS = 200
TIME_LIMIT_SECONDS = 1.5


def _group(file_number: int, units: tuple[int, ...] = UNITS) -> FileGroup:
    """A file with one hit per unit; the best hit is the last one (page 27)."""
    path = FICTIONAL_FOLDER / f"file-{file_number}.pdf"
    hits = tuple(replace(make_hit(unit), file_path=path, unit_number=unit) for unit in units)
    return FileGroup(
        file_path=path,
        kind=FileKind.PDF,
        needs_ocr=False,
        hit_count=len(units),
        units=units,
        best=hits[-1],
        hits=hits,
        score=1.0,
    )


class GroupedService(FakeSearchService):
    """Two hits in every file, grouped or not. ``file_calls`` records the grouped searches."""

    def search_files(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> FileSearchResult:
        """One page of groups; the total number of hits is twice the number of files."""
        self.file_calls.append(SearchCall(text, mode, filters, page, page_size))
        first = (page - 1) * page_size
        count = max(0, min(page_size, self.total - first))
        groups = tuple(_group(first + offset + 1) for offset in range(count))
        return FileSearchResult(
            groups=groups,
            total_files=self.total,
            total_hits=2 * self.total,
            page=page,
            page_size=page_size,
            elapsed=0.01,
        )


def _hit(model: ResultListModel, row: int) -> SearchHit:
    """The hit a row stands for; the rows of these tests always have one."""
    hit = model.hit_at(row)
    assert hit is not None, f"row {row} has no hit"
    return hit


def _search(
    service: FakeSearchService,
    *,
    grouped: bool = True,
    remember: Callable[[bool], None] | None = None,
) -> SearchViewModel:
    return SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=sync_runner,
        grouped=grouped,
        remember_grouped=remember,
    )


def _run(search: SearchViewModel, text: str = "test result") -> None:
    search.set_query(text)
    search.run()


def _list(qtbot: QtBot, search: SearchViewModel) -> tuple[ResultListView, ResultListModel]:
    model = ResultListModel(
        search.results, files=search.files, shows_groups=lambda: search.showing_groups
    )
    view = ResultListView(None, model.set_expanded)
    qtbot.addWidget(view)
    view.setModel(model)
    view.setItemDelegate(HitDelegate(model, english_catalog()))
    view.setUniformItemSizes(False)
    view.resize(480, 480)
    view.show()
    qtbot.waitExposed(view)
    return view, model


def test_grouped_is_the_default_and_lists_one_row_per_file(qtbot: QtBot) -> None:
    service = GroupedService(total=3)
    search = _search(service)
    _run(search)
    _view, model = _list(qtbot, search)

    assert len(service.file_calls) == 1
    assert service.calls == []
    assert model.rowCount() == 3
    assert model.kind_at(0) is RowKind.FILE


def test_expanding_a_file_inserts_one_sub_row_per_hit(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    _view, model = _list(qtbot, search)
    inserted: list[tuple[int, int]] = []
    model.rowsInserted.connect(lambda _parent, first, last: inserted.append((first, last)))

    assert model.set_expanded(0, True) is True

    assert model.rowCount() == 3 + len(UNITS)
    assert inserted == [(1, len(UNITS))]
    assert model.kind_at(1) is RowKind.SUB
    assert model.kind_at(3) is RowKind.FILE
    assert model.index(0).data(EXPANDED_ROLE) is True


def test_collapsing_removes_the_sub_rows_again(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    _view, model = _list(qtbot, search)
    model.set_expanded(0, True)
    removed: list[tuple[int, int]] = []
    model.rowsRemoved.connect(lambda _parent, first, last: removed.append((first, last)))

    model.set_expanded(0, False)

    assert model.rowCount() == 3
    assert removed == [(1, len(UNITS))]


def test_file_row_is_the_best_hit_and_each_sub_row_is_its_unit(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    _view, model = _list(qtbot, search)
    model.set_expanded(0, True)

    assert _hit(model, 0).unit_number == 27
    assert _hit(model, 1).unit_number == 25
    assert _hit(model, 2).unit_number == 27
    assert _hit(model, 3).file_path == FICTIONAL_FOLDER / "file-2.pdf"


def test_selecting_a_sub_row_selects_its_unit(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    view, model = _list(qtbot, search)
    model.set_expanded(0, True)

    view.setCurrentIndex(model.index(1))

    current = view.currentIndex().row()
    assert model.kind_at(current) is RowKind.SUB
    assert _hit(model, current).unit_number == 25


def test_arrow_click_toggles_the_file_row_and_text_click_does_not(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    view, model = _list(qtbot, search)
    rect = view.visualRect(model.index(0))

    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(rect.right() - 6, rect.center().y())
    )
    expanded_rows = model.rowCount()
    QTest.mouseClick(
        view.viewport(), Qt.MouseButton.LeftButton, pos=QPoint(rect.left() + 120, rect.top() + 8)
    )

    assert expanded_rows == 3 + len(UNITS)
    assert model.rowCount() == 3 + len(UNITS)


def test_right_and_left_keys_expand_and_collapse_the_file_row(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    view, model = _list(qtbot, search)
    view.setCurrentIndex(model.index(0))
    view.setFocus()

    QTest.keyClick(view, Qt.Key.Key_Right)
    expanded_rows = model.rowCount()
    QTest.keyClick(view, Qt.Key.Key_Left)

    assert expanded_rows == 3 + len(UNITS)
    assert model.rowCount() == 3


def test_enter_on_a_file_row_toggles_it(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    view, model = _list(qtbot, search)
    view.setCurrentIndex(model.index(0))
    view.setFocus()

    QTest.keyClick(view, Qt.Key.Key_Return)

    assert model.rowCount() == 3 + len(UNITS)


def test_a_new_search_collapses_every_file(qtbot: QtBot) -> None:
    search = _search(GroupedService(total=3))
    _run(search)
    _view, model = _list(qtbot, search)
    model.set_expanded(0, True)

    _run(search, "another search")

    assert model.rowCount() == 3


def test_toggle_switches_to_the_flat_list_and_runs_the_search_again(qtbot: QtBot) -> None:
    service = GroupedService(total=3)
    search = _search(service)
    _run(search)
    _view, model = _list(qtbot, search)

    search.set_grouped(False)
    _run(search)

    assert len(service.calls) == 1
    assert len(service.file_calls) == 1
    assert search.showing_groups is False
    assert model.kind_at(0) is RowKind.HIT
    assert model.rowCount() == 3


def test_the_choice_is_remembered_through_the_saver(tmp_path: Path) -> None:
    config = tmp_path / "config.toml"
    write_settings(Settings(workers=3), config)
    saver = group_preference_saver(config)

    saver(False)
    stored = load_settings(config)

    assert stored.group_by_file is False
    assert stored.workers == 3


def test_the_view_model_hands_the_choice_to_the_saver() -> None:
    chosen: list[bool] = []
    search = _search(GroupedService(total=3), grouped=True, remember=chosen.append)

    search.set_grouped(False)
    search.set_grouped(True)

    assert chosen == [False, True]
    assert search.grouped is True


def _no_launch(args: object) -> None:
    raise AssertionError(f"the search window must not start the indexer: {args!r}")


def _window(qtbot: QtBot, catalog: Catalog, search: SearchViewModel) -> MainWindow:
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog)
    qtbot.addWidget(window)
    window.show()
    return window


def test_summary_counts_files_and_pages_and_the_box_is_checked(qtbot: QtBot) -> None:
    service = GroupedService(total=3)
    search = _search(service)
    window = _window(qtbot, english_catalog(), search)
    _run(search)

    assert window.search_page._message.text() == "3 files, 6 pages"
    assert window.search_page.filters._group.isChecked() is True


def test_unchecking_group_by_file_runs_a_flat_search(qtbot: QtBot) -> None:
    service = GroupedService(total=3)
    search = _search(service)
    window = _window(qtbot, english_catalog(), search)
    _run(search)

    window.search_page.filters._group.setChecked(False)

    assert search.grouped is False
    assert len(service.calls) == 1
    assert window.search_page._message.text() == "Found 3 results in 0.02 s"


class PagedFiles:
    """Answers every page request at once and counts them."""

    def __init__(self) -> None:
        self.model: ResultModel[FileGroup] | None = None
        self.pages_asked: list[int] = []

    def __call__(self, generation: int, page: int) -> None:
        assert self.model is not None
        self.pages_asked.append(page)
        first = (page - 1) * PAGE_SIZE
        count = min(PAGE_SIZE, TOTAL_FILES - first)
        groups = [_group(first + offset + 1) for offset in range(count)]
        self.model.supply(generation, page, groups)


def test_ten_thousand_file_groups_scroll_fast_and_load_only_shown_pages(qtbot: QtBot) -> None:
    source = PagedFiles()
    files: ResultModel[FileGroup] = ResultModel(source)
    source.model = files
    files.reset(TOTAL_FILES)
    hits: ResultModel[SearchHit] = ResultModel(lambda _generation, _page: None)
    model = ResultListModel(hits, files=files, shows_groups=lambda: True)
    view = ResultListView(None, model.set_expanded)
    qtbot.addWidget(view)
    view.setModel(model)
    view.setItemDelegate(HitDelegate(model, english_catalog()))
    view.setUniformItemSizes(False)
    view.resize(480, 320)
    view.show()
    qtbot.waitExposed(view)

    started = time.perf_counter()
    view.scrollToBottom()
    view.grab()
    for _step in range(FETCH_STEPS):
        model.fetchMore(QModelIndex())
    elapsed = time.perf_counter() - started

    assert elapsed < TIME_LIMIT_SECONDS, f"scroll took {elapsed:.3f} s"
    assert model.rowCount() == TOTAL_FILES
    assert source.pages_asked, "the bottom rows must have been loaded"
    assert len(set(source.pages_asked)) < (TOTAL_FILES // PAGE_SIZE) // 2
    assert len(source.pages_asked) <= MAX_CACHED_PAGES
