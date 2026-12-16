"""Saved and recent searches (M5-T06): record, dedupe, limit, save, list, rename, delete, touch.

Runs on a temporary ``index.db``. The clock is fake, so the order of uses is exact. Queries are
fictional phrases; a marker word is used to check that no query text reaches the logs.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_spec import (
    FilterSpec,
    MatchType,
    Period,
    SearchMode,
    SearchOptions,
    SortOrder,
)
from docsearch.index.codec import decode_filters, encode_filters, to_db_time
from docsearch.index.db import IndexDatabaseError, connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from docsearch.services.saved_searches import (
    RECENT_LIMIT,
    EmptyQueryError,
    InvalidNameError,
    SavedSearchNotFoundError,
    SavedSearchService,
)

START = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
LOG_MARKER = "zqmarker"


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.current = START

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: int = 60) -> None:
        self.current = self.current + timedelta(seconds=seconds)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def service(db_path: Path, clock: FakeClock) -> SavedSearchService:
    return SavedSearchService(connect=lambda: open_migrated_index(db_path), clock=clock)


def _names(searches: tuple[SavedSearch, ...]) -> list[str]:
    return [item.name for item in searches]


# --- recent searches --------------------------------------------------------------------------
def test_recorded_search_is_listed_as_recent_with_its_query_as_name(
    service: SavedSearchService,
) -> None:
    service.record_recent("hop dong thue", SearchMode.NORMAL, None)

    recent = service.list(SavedSearchKind.RECENT)

    assert len(recent) == 1
    assert recent[0].name == "hop dong thue"
    assert recent[0].query == "hop dong thue"
    assert recent[0].kind is SavedSearchKind.RECENT
    assert recent[0].filters == FilterSpec()
    assert recent[0].created_at == START
    assert recent[0].last_used_at == START


def test_identical_search_only_moves_its_time_forward(
    service: SavedSearchService, clock: FakeClock
) -> None:
    service.record_recent("tong tien", SearchMode.NORMAL, None)
    clock.advance(120)

    service.record_recent("tong tien", SearchMode.NORMAL, None)

    recent = service.list(SavedSearchKind.RECENT)
    assert len(recent) == 1
    assert recent[0].created_at == START
    assert recent[0].last_used_at == START + timedelta(seconds=120)


def test_same_query_with_another_mode_or_filter_is_a_separate_entry(
    service: SavedSearchService,
) -> None:
    service.record_recent("tong tien", SearchMode.NORMAL, None)
    service.record_recent("tong tien", SearchMode.EXACT, None)
    service.record_recent("tong tien", SearchMode.NORMAL, FilterSpec(kinds=("pdf",)))

    assert len(service.list(SavedSearchKind.RECENT)) == 3


def test_recent_list_keeps_only_the_newest_twenty(
    service: SavedSearchService, clock: FakeClock
) -> None:
    for number in range(RECENT_LIMIT + 5):
        service.record_recent(f"query {number}", SearchMode.NORMAL, None)
        clock.advance()

    recent = service.list(SavedSearchKind.RECENT)

    assert len(recent) == RECENT_LIMIT
    expected = [f"query {number}" for number in range(RECENT_LIMIT + 4, 4, -1)]
    assert _names(recent) == expected


def test_recent_list_is_newest_first(service: SavedSearchService, clock: FakeClock) -> None:
    service.record_recent("first", SearchMode.NORMAL, None)
    clock.advance()
    service.record_recent("second", SearchMode.NORMAL, None)
    clock.advance()
    service.record_recent("first", SearchMode.NORMAL, None)

    assert _names(service.list(SavedSearchKind.RECENT)) == ["first", "second"]


def test_blank_query_is_not_recorded(service: SavedSearchService) -> None:
    service.record_recent("   ", SearchMode.NORMAL, None)

    assert service.list(SavedSearchKind.RECENT) == ()


def test_touch_moves_a_search_to_the_top(service: SavedSearchService, clock: FakeClock) -> None:
    service.record_recent("old", SearchMode.NORMAL, None)
    clock.advance()
    service.record_recent("new", SearchMode.NORMAL, None)
    old_id = service.list(SavedSearchKind.RECENT)[1].id
    clock.advance()

    service.touch(old_id)

    recent = service.list(SavedSearchKind.RECENT)
    assert _names(recent) == ["old", "new"]
    assert recent[0].last_used_at == START + timedelta(seconds=120)


def test_touch_of_unknown_id_is_a_clean_error(service: SavedSearchService) -> None:
    with pytest.raises(SavedSearchNotFoundError):
        service.touch(9999)


# --- saved searches ---------------------------------------------------------------------------
def test_saved_search_is_listed_by_name_and_keeps_its_definition(
    service: SavedSearchService,
) -> None:
    filters = FilterSpec(folder="Hop dong\\2024", kinds=("pdf",))
    service.save("  Thue 2024  ", "thue", SearchMode.FUZZY, filters)
    service.save("Bien ban", "bien ban", SearchMode.NORMAL, None)

    saved = service.list(SavedSearchKind.SAVED)

    assert _names(saved) == ["Bien ban", "Thue 2024"]
    assert saved[1].query == "thue"
    assert saved[1].mode is SearchMode.FUZZY
    assert saved[1].filters == filters
    assert saved[1].kind is SavedSearchKind.SAVED


def test_saving_does_not_put_the_search_in_recent(service: SavedSearchService) -> None:
    service.save("Named", "named query", SearchMode.NORMAL, None)

    assert service.list(SavedSearchKind.RECENT) == ()


def test_save_returns_the_new_id(service: SavedSearchService) -> None:
    search_id = service.save("Named", "named query", SearchMode.NORMAL, None)

    assert [item.id for item in service.list(SavedSearchKind.SAVED)] == [search_id]


def test_rename_changes_the_name_only(service: SavedSearchService) -> None:
    search_id = service.save("Old name", "some query", SearchMode.EXACT, None)

    service.rename(search_id, "  New name ")

    (renamed,) = service.list(SavedSearchKind.SAVED)
    assert renamed.name == "New name"
    assert renamed.query == "some query"
    assert renamed.mode is SearchMode.EXACT


@pytest.mark.parametrize("name", ["", "   ", "\t\n"])
def test_blank_name_is_refused_on_save(service: SavedSearchService, name: str) -> None:
    with pytest.raises(InvalidNameError):
        service.save(name, "some query", SearchMode.NORMAL, None)
    assert service.list(SavedSearchKind.SAVED) == ()


@pytest.mark.parametrize("name", ["", "  "])
def test_blank_name_is_refused_on_rename(service: SavedSearchService, name: str) -> None:
    search_id = service.save("Keep", "some query", SearchMode.NORMAL, None)

    with pytest.raises(InvalidNameError):
        service.rename(search_id, name)
    assert _names(service.list(SavedSearchKind.SAVED)) == ["Keep"]


def test_rename_of_unknown_id_is_a_clean_error(service: SavedSearchService) -> None:
    with pytest.raises(SavedSearchNotFoundError):
        service.rename(9999, "Anything")


def test_blank_query_is_refused_on_save(service: SavedSearchService) -> None:
    with pytest.raises(EmptyQueryError):
        service.save("Named", "  ", SearchMode.NORMAL, None)


def test_delete_removes_the_search(service: SavedSearchService) -> None:
    keep = service.save("Keep", "keep query", SearchMode.NORMAL, None)
    drop = service.save("Drop", "drop query", SearchMode.NORMAL, None)

    service.delete(drop)

    assert [item.id for item in service.list(SavedSearchKind.SAVED)] == [keep]


def test_delete_of_unknown_id_is_a_clean_error(service: SavedSearchService) -> None:
    search_id = service.save("Drop", "drop query", SearchMode.NORMAL, None)
    service.delete(search_id)

    with pytest.raises(SavedSearchNotFoundError):
        service.delete(search_id)


def test_delete_works_on_recent_entries_too(service: SavedSearchService) -> None:
    service.record_recent("gone soon", SearchMode.NORMAL, None)
    (recent,) = service.list(SavedSearchKind.RECENT)

    service.delete(recent.id)

    assert service.list(SavedSearchKind.RECENT) == ()


# --- filters round trip -----------------------------------------------------------------------
FILTER_CASES = [
    FilterSpec(),
    FilterSpec(folder="Contracts"),
    FilterSpec(folder="D:\\Tai lieu\\Hợp đồng 2024", kinds=("pdf", "docx", "doc")),
    FilterSpec(kinds=("doc",), modified_from=date(2024, 1, 2)),
    FilterSpec(modified_to=date(2023, 12, 31)),
    FilterSpec(
        folder="Ke toan\\Quy 1",
        kinds=("docx",),
        modified_from=date(2020, 2, 29),
        modified_to=date(2024, 3, 31),
    ),
]


@pytest.mark.parametrize("filters", FILTER_CASES)
def test_filters_survive_a_save_and_list_round_trip(
    service: SavedSearchService, filters: FilterSpec
) -> None:
    service.save("Round trip", "query", SearchMode.NORMAL, filters)

    (stored,) = service.list(SavedSearchKind.SAVED)

    assert stored.filters == filters


@pytest.mark.parametrize("filters", FILTER_CASES)
def test_filters_survive_a_recent_round_trip(
    service: SavedSearchService, filters: FilterSpec
) -> None:
    service.record_recent("query", SearchMode.NORMAL, filters)

    (stored,) = service.list(SavedSearchKind.RECENT)

    assert stored.filters == filters


@pytest.mark.parametrize("mode", list(SearchMode))
def test_every_mode_round_trips(service: SavedSearchService, mode: SearchMode) -> None:
    service.save("Mode", "query", mode, None)

    (stored,) = service.list(SavedSearchKind.SAVED)

    assert stored.mode is mode


def test_none_filters_are_stored_as_empty_filters(service: SavedSearchService) -> None:
    service.save("No filters", "query", SearchMode.NORMAL, None)

    (stored,) = service.list(SavedSearchKind.SAVED)

    assert stored.filters == FilterSpec()


def test_filter_json_is_canonical_and_exact() -> None:
    filters = FilterSpec(folder="A\\B", kinds=("pdf",), modified_from=date(2024, 5, 6))

    text = encode_filters(filters)

    assert text == encode_filters(decode_filters(text))
    assert decode_filters(text) == filters
    assert '"modified_from":"2024-05-06"' in text
    assert '"folder":"A\\\\B"' in text


def test_damaged_filter_text_raises_a_database_error(
    service: SavedSearchService, db_path: Path
) -> None:
    service.save("Damaged", "query", SearchMode.NORMAL, None)
    conn = connect(db_path)
    try:
        conn.execute("UPDATE saved_searches SET filters_json = 'not json'")
    finally:
        conn.close()

    with pytest.raises(IndexDatabaseError):
        service.list(SavedSearchKind.SAVED)


# --- privacy ----------------------------------------------------------------------------------
def test_query_text_never_reaches_the_logs(
    service: SavedSearchService, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    query = f"{LOG_MARKER} tong tien"

    service.record_recent(query, SearchMode.NORMAL, None)
    search_id = service.save("Named", query, SearchMode.NORMAL, None)
    service.rename(search_id, "Renamed")
    service.delete(search_id)
    with pytest.raises(SavedSearchNotFoundError):
        service.delete(search_id)

    assert LOG_MARKER not in caplog.text


# --- migration --------------------------------------------------------------------------------
def test_database_at_version_five_upgrades_and_keeps_its_data(db_path: Path) -> None:
    steps = discover_migrations()
    conn = connect(db_path)
    try:
        apply_migrations(conn, steps[:5])
        assert current_version(conn) == 5
        conn.execute("INSERT INTO roots (path) VALUES ('Contracts')")
    finally:
        conn.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps) == 10
        roots = upgraded.execute("SELECT COUNT(*) FROM roots").fetchone()
        assert roots is not None and int(roots[0]) == 1
        tables = {
            str(row[0])
            for row in upgraded.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        assert "saved_searches" in tables
    finally:
        upgraded.close()

    upgraded_service = SavedSearchService(
        connect=lambda: open_migrated_index(db_path), clock=FakeClock()
    )
    upgraded_service.save("After upgrade", "query", SearchMode.NORMAL, FilterSpec(kinds=("pdf",)))
    (stored,) = upgraded_service.list(SavedSearchKind.SAVED)
    assert stored.filters == FilterSpec(kinds=("pdf",))


def test_kind_column_refuses_unknown_values(db_path: Path) -> None:
    conn = open_migrated_index(db_path)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            conn.execute(
                "INSERT INTO saved_searches (name, kind, query, mode, filters_json, created_at, "
                "last_used_at) VALUES ('x', 'other', 'q', 'normal', '{}', 'a', 'a')"
            )
    finally:
        conn.close()


# --- options (M11-T04, D-080) -----------------------------------------------------------------
def test_saved_search_with_options_round_trips(service: SavedSearchService) -> None:
    options = SearchOptions(match=MatchType.ANY, sort=SortOrder.NEWEST, period=Period.LAST_QUARTER)

    service.save("Any word, last quarter, newest", "hop dong", SearchMode.NORMAL, None, options)

    (stored,) = service.list(SavedSearchKind.SAVED)
    assert stored.options == options


def test_old_row_loads_with_default_options(db_path: Path) -> None:
    steps = discover_migrations()
    conn = connect(db_path)
    try:
        apply_migrations(conn, steps[:8])
        assert current_version(conn) == 8
        conn.execute(
            "INSERT INTO saved_searches (name, kind, query, mode, filters_json, created_at, "
            "last_used_at) VALUES (?, 'saved', 'hop dong', 'normal', ?, ?, ?)",
            ("Old search", encode_filters(FilterSpec()), to_db_time(START), to_db_time(START)),
        )
    finally:
        conn.close()

    upgraded_service = SavedSearchService(
        connect=lambda: open_migrated_index(db_path), clock=FakeClock()
    )
    (stored,) = upgraded_service.list(SavedSearchKind.SAVED)

    assert stored.name == "Old search"
    # the migration stores the old rows as All words, the match they were made with (D-093)
    assert stored.options == SearchOptions(match=MatchType.ALL)


def test_recent_searches_differing_only_in_options_are_two_rows(
    service: SavedSearchService,
) -> None:
    service.record_recent("hop dong", SearchMode.NORMAL, None, SearchOptions())
    service.record_recent("hop dong", SearchMode.NORMAL, None, SearchOptions(sort=SortOrder.NEWEST))

    recent = service.list(SavedSearchKind.RECENT)

    assert len(recent) == 2
    assert {item.options for item in recent} == {
        SearchOptions(),
        SearchOptions(sort=SortOrder.NEWEST),
    }


def test_same_recent_search_with_same_options_is_touched_once(
    service: SavedSearchService, clock: FakeClock
) -> None:
    options = SearchOptions(match=MatchType.PHRASE, period=Period.THIS_YEAR)
    service.record_recent("hop dong", SearchMode.NORMAL, None, options)
    clock.advance(300)

    service.record_recent("hop dong", SearchMode.NORMAL, None, options)

    recent = service.list(SavedSearchKind.RECENT)
    assert len(recent) == 1
    assert recent[0].last_used_at == START + timedelta(seconds=300)
