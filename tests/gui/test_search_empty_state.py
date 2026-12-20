"""The empty state of the Search tab (M14-T08): recent searches as links and three example tips.

Visible before a search, while the box and the filters are empty; hidden once a query or a filter
is set, shown again when the box is cleared.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from PySide6.QtWidgets import QLabel, QMainWindow, QPushButton
from pytestqt.qtbot import QtBot

from docsearch.domain.saved_search import SavedSearch
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import recent_label
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.empty_state import EMPTY_RECENT_MAX
from docsearch.gui.views.search_page import SearchPage
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, english_catalog, sync_runner
from tests.gui.search_header_support import FakeSaved, saved_entry

pytestmark = pytest.mark.gui

TIP_KEYS = ("empty.tip1", "empty.tip2", "empty.tip3")


def make_page(
    qtbot: QtBot, catalog: Catalog, saved: Any = None
) -> tuple[SearchPage, SearchViewModel]:
    search = SearchViewModel(
        service=FakeSearchService(total=3),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    host = QMainWindow()
    qtbot.addWidget(host)
    page = SearchPage(search, catalog, host, saved=saved)
    host.setCentralWidget(page)
    host.resize(900, 700)
    host.show()
    qtbot.waitExposed(host)
    return page, search


def _links(page: SearchPage) -> list[QPushButton]:
    return [button for button in page._empty.findChildren(QPushButton)]


def _texts(page: SearchPage) -> list[str]:
    return [label.text() for label in page._empty.findChildren(QLabel)]


def _recent(count: int) -> tuple[SavedSearch, ...]:
    return tuple(saved_entry(number, "", f"query {number}") for number in range(1, count + 1))


@pytest.fixture
def catalog() -> Catalog:
    return english_catalog()


def test_the_empty_state_shows_before_a_search_and_hides_on_a_search(
    qtbot: QtBot, catalog: Catalog
) -> None:
    page, search = make_page(qtbot, catalog)
    assert page._empty.isVisibleTo(page)
    assert not page._list.isVisibleTo(page)
    page._edit.setText("hop dong")
    search.run()
    assert not page._empty.isVisibleTo(page)
    assert page._list.isVisibleTo(page)


def test_clearing_the_box_shows_the_empty_state_again(qtbot: QtBot, catalog: Catalog) -> None:
    page, _search = make_page(qtbot, catalog)
    page._edit.setText("hop dong")
    assert not page._empty.isVisibleTo(page)
    page._edit.clear()
    assert page._empty.isVisibleTo(page)


def test_a_filter_hides_the_empty_state_even_with_an_empty_box(
    qtbot: QtBot, catalog: Catalog
) -> None:
    page, search = make_page(qtbot, catalog)
    search.set_folder(Path("Contracts"))
    assert not page._empty.isVisibleTo(page)


def test_recent_searches_are_links_that_rerun_their_search(qtbot: QtBot, catalog: Catalog) -> None:
    saved = FakeSaved(recent=_recent(2))
    page, _search = make_page(qtbot, catalog, saved=saved)
    links = _links(page)
    assert [link.text() for link in links] == [
        recent_label(entry, catalog.t) for entry in _recent(2)
    ]
    links[1].click()
    assert saved.rerun_calls == [2]


def test_at_most_five_recent_searches_are_listed(qtbot: QtBot, catalog: Catalog) -> None:
    page, _search = make_page(qtbot, catalog, saved=FakeSaved(recent=_recent(7)))
    assert len(_links(page)) == EMPTY_RECENT_MAX == 5


@pytest.mark.parametrize("language", ["vi", "en"])
def test_three_tips_are_present_in_both_languages(
    qtbot: QtBot, catalog: Catalog, language: str
) -> None:
    catalog.set_language(language)
    page, _search = make_page(qtbot, catalog, saved=FakeSaved(recent=_recent(1)))
    texts = _texts(page)
    for key in TIP_KEYS:
        assert catalog.t(key) in texts, (language, key)
        assert catalog.t(key) != ""
    assert len(TIP_KEYS) == 3
    assert catalog.t("empty.title") in texts
    catalog.set_language("en")


def test_vietnamese_tips_use_diacritics_and_english_tips_do_not(catalog: Catalog) -> None:
    catalog.set_language("vi")
    vietnamese = " ".join(catalog.t(key) for key in TIP_KEYS)
    assert any(ord(char) > 127 for char in vietnamese)
    catalog.set_language("en")
    english = " ".join(catalog.t(key) for key in TIP_KEYS)
    assert all(ord(char) < 128 for char in english)
    assert "year:2024" in english
    assert "1.500.000" in english


def test_the_state_has_no_recent_links_without_saved_searches(
    qtbot: QtBot, catalog: Catalog
) -> None:
    page, _search = make_page(qtbot, catalog, saved=None)
    assert _links(page) == []
    assert catalog.t("empty.tip1") in _texts(page)


def test_a_new_recent_search_refreshes_the_links(qtbot: QtBot, catalog: Catalog) -> None:
    saved = FakeSaved(recent=())
    page, _search = make_page(qtbot, catalog, saved=saved)
    assert _links(page) == []
    saved.recent = _recent(1)
    page._empty._fill_recent()
    assert len(_links(page)) == 1
