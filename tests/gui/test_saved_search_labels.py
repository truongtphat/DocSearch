"""Labels and tooltips of recent and saved searches show their options (M11-T15). No real data.

The queries, names and folders here are fictional. The options use the same texts as the
"Filtered: ..." line, so the tests compare against the English catalog.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

from PySide6.QtGui import QAction
from pytestqt.qtbot import QtBot

from docsearch.domain.enums import FileKind
from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_spec import FilterSpec, Period, SearchMode, SearchOptions, SortOrder
from docsearch.gui.viewmodels.saved_searches_vm import (
    SavedSearchesViewModel,
    entry_state,
    recent_label,
    tooltip,
)
from docsearch.gui.viewmodels.search_options import OptionsState, describe, filtered_line
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.views.history_menu import HistoryMenu
from docsearch.search.query import MatchType
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)
from tests.gui.test_saved_searches_vm import FakeSavedService

START = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
FOLDER = "Fictional Archive\\Contracts"
QUERY = "Công"


def _entry(
    *,
    query: str = QUERY,
    name: str = "",
    kind: SavedSearchKind = SavedSearchKind.RECENT,
    mode: SearchMode = SearchMode.NORMAL,
    filters: FilterSpec | None = None,
    options: SearchOptions | None = None,
    entry_id: int = 1,
) -> SavedSearch:
    return SavedSearch(
        id=entry_id,
        name=name or query,
        kind=kind,
        query=query,
        mode=mode,
        filters=filters or FilterSpec(),
        created_at=START,
        last_used_at=START,
        options=options or SearchOptions(),
    )


# --- entry_state ------------------------------------------------------------------------------
def test_entry_state_of_a_default_entry_is_the_default_state() -> None:
    assert entry_state(_entry()) == OptionsState()


def test_entry_state_holds_every_option_of_a_stored_search() -> None:
    entry = _entry(
        mode=SearchMode.EXACT,
        filters=FilterSpec(
            folder=FOLDER,
            kinds=("pdf", "docx"),
            modified_from=date(2026, 1, 1),
            modified_to=date(2026, 3, 31),
        ),
        options=SearchOptions(
            match=MatchType.ANY, sort=SortOrder.NEWEST, period=Period.LAST_QUARTER
        ),
    )

    assert entry_state(entry) == OptionsState(
        match=MatchType.ANY,
        mode=SearchMode.EXACT,
        period=Period.LAST_QUARTER,
        date_from=date(2026, 1, 1),
        date_to=date(2026, 3, 31),
        kinds=frozenset({FileKind.PDF, FileKind.DOCX}),
        folder=Path(FOLDER),
        sort=SortOrder.NEWEST,
    )


def test_entry_state_drops_unknown_type_names() -> None:
    entry = _entry(filters=FilterSpec(kinds=("pdf", "not-a-kind")))

    assert entry_state(entry).kinds == frozenset({FileKind.PDF})


# --- recent_label and tooltip -----------------------------------------------------------------
def test_recent_label_of_a_default_entry_is_just_the_query() -> None:
    assert recent_label(_entry(), english_catalog().t) == QUERY


def test_recent_label_shows_the_match_and_the_period_in_english() -> None:
    entry = _entry(options=SearchOptions(MatchType.ANY, period=Period.LAST_QUARTER))

    assert recent_label(entry, english_catalog().t) == f"{QUERY} · Any word · Last quarter"


def test_recent_label_lists_the_parts_in_the_order_of_the_filtered_line() -> None:
    entry = _entry(
        query="Hợp đồng",
        mode=SearchMode.FUZZY,
        filters=FilterSpec(folder=FOLDER, kinds=("pdf",)),
    )
    translate = english_catalog().t

    assert recent_label(entry, translate) == (
        f"Hợp đồng · Allow small spelling differences · Type: PDF · Folder: {Path(FOLDER)}"
    )


def test_recent_label_is_the_query_followed_by_the_described_options() -> None:
    entry = _entry(options=SearchOptions(MatchType.ANY, sort=SortOrder.OLDEST))
    translate = english_catalog().t
    described = describe(entry_state(entry), translate)

    assert described == "Any word · Oldest first"
    assert recent_label(entry, translate) == f"{QUERY} · {described}"


def test_tooltip_of_a_saved_entry_has_its_query_and_options_not_its_name() -> None:
    entry = _entry(
        kind=SavedSearchKind.SAVED,
        name="Contracts 2026",
        options=SearchOptions(MatchType.ANY),
    )

    text = tooltip(entry, english_catalog().t)

    assert QUERY in text
    assert "Any word" in text
    assert "Contracts 2026" not in text


def test_tooltip_of_a_default_entry_is_just_the_query() -> None:
    assert tooltip(_entry(), english_catalog().t) == QUERY


# --- the widget --------------------------------------------------------------------------------
def _menu(qtbot: QtBot, service: FakeSavedService) -> HistoryMenu:
    catalog = english_catalog()
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    saved = SavedSearchesViewModel(
        service=service,
        search=search,
        index_exists=lambda: True,
        runner=sync_runner,
    )
    menu = HistoryMenu(saved, catalog, None)
    qtbot.addWidget(menu)
    saved.refresh()
    menu.aboutToShow.emit()
    return menu


def _recent_actions(menu: HistoryMenu) -> list[QAction]:
    """The run entries of the Recent part: plain actions, not sections, submenus or dim lines."""
    return [
        action
        for action in menu.actions()
        if not action.isSeparator() and action.menu() is None and action.isEnabled()
    ]


def test_entries_that_differ_only_in_options_show_different_texts(qtbot: QtBot) -> None:
    service = FakeSavedService()
    service.rows[1] = _entry(entry_id=1)
    service.rows[2] = _entry(entry_id=2, options=SearchOptions(MatchType.ANY))
    menu = _menu(qtbot, service)

    texts = [action.text() for action in _recent_actions(menu)]

    assert sorted(texts) == sorted([QUERY, f"{QUERY} · Any word"])


def test_a_saved_entry_shows_its_name_and_the_options_in_its_tooltip(qtbot: QtBot) -> None:
    service = FakeSavedService()
    service.rows[7] = _entry(
        entry_id=7,
        kind=SavedSearchKind.SAVED,
        name="Contracts 2026",
        options=SearchOptions(MatchType.ANY),
    )
    menu = _menu(qtbot, service)

    saved = next(action for action in menu.actions() if action.text() == "Contracts 2026")
    assert saved.toolTip() == f"{QUERY} · Any word"


def test_recent_items_carry_their_tooltip(qtbot: QtBot) -> None:
    service = FakeSavedService()
    service.rows[3] = _entry(entry_id=3, options=SearchOptions(sort=SortOrder.NEWEST))
    menu = _menu(qtbot, service)

    assert _recent_actions(menu)[0].toolTip() == f"{QUERY} · Newest first"


# --- the "Filtered" line is unchanged ---------------------------------------------------------
def test_filtered_line_still_names_the_options_in_use() -> None:
    translate = english_catalog().t
    state = OptionsState(match=MatchType.ANY, sort=SortOrder.NEWEST)

    assert filtered_line(state, translate) == "Filtered: Any word · Newest first"


def test_describe_is_none_on_defaults_and_has_no_prefix() -> None:
    translate = english_catalog().t

    assert describe(OptionsState(), translate) is None
    assert filtered_line(OptionsState(), translate) is None
    assert describe(OptionsState(match=MatchType.ANY), translate) == "Any word"
