"""Saved and recent searches view model (M5-T06): lists, save, rename, delete, rerun. No Qt.

The service is an in-memory fake with the same rules as the real one (blank names and queries
refused, unknown ids raise). The search window is the real view model with a fake search service.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_spec import FilterSpec, SearchMode, SearchOptions
from docsearch.gui.viewmodels.saved_searches_vm import (
    ERROR_EMPTY,
    ERROR_MISSING,
    ERROR_NAME,
    ERROR_SAVED,
    SavedSearchesViewModel,
)
from docsearch.gui.viewmodels.search_vm import Runner, SearchRequest, SearchViewModel
from docsearch.index.db import IndexDatabaseError
from docsearch.services.saved_searches import (
    EmptyQueryError,
    InvalidNameError,
    SavedSearchNotFoundError,
)
from tests.gui.search_fakes import (
    DeferredRunner,
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)

_NO_OPTIONS = SearchOptions()


pytestmark = pytest.mark.gui

START = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
FILTERS = FilterSpec(
    folder="Contracts",
    kinds=("pdf", "docx"),
    modified_from=date(2024, 1, 1),
    modified_to=date(2024, 12, 31),
)


class FakeSavedService:
    """In-memory saved and recent searches. ``fail_with`` is raised by every call when set."""

    def __init__(self) -> None:
        self.rows: dict[int, SavedSearch] = {}
        self.next_id = 1
        self.calls: list[str] = []
        self.fail_with: Exception | None = None

    def _check(self, call: str) -> None:
        self.calls.append(call)
        if self.fail_with is not None:
            raise self.fail_with

    def _add(
        self, kind: SavedSearchKind, name: str, query: str, mode: SearchMode, spec: FilterSpec
    ) -> int:
        search_id = self.next_id
        self.next_id += 1
        self.rows[search_id] = SavedSearch(
            id=search_id,
            name=name,
            kind=kind,
            query=query,
            mode=mode,
            filters=spec,
            created_at=START,
            last_used_at=START + timedelta(seconds=search_id),
        )
        return search_id

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> None:
        self._check("record_recent")
        if query.strip():
            self._add(SavedSearchKind.RECENT, query, query, mode, filters or FilterSpec())

    def save(
        self,
        name: str,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> int:
        self._check("save")
        if not name.strip():
            raise InvalidNameError("the search name is empty")
        if not query.strip():
            raise EmptyQueryError("the search text is empty")
        return self._add(SavedSearchKind.SAVED, name.strip(), query, mode, filters or FilterSpec())

    def list(self, kind: SavedSearchKind) -> tuple[SavedSearch, ...]:
        self._check("list")
        rows = [row for row in self.rows.values() if row.kind is kind]
        if kind is SavedSearchKind.RECENT:
            return tuple(sorted(rows, key=lambda row: row.last_used_at, reverse=True))
        return tuple(sorted(rows, key=lambda row: row.name.lower()))

    def rename(self, search_id: int, name: str) -> None:
        self._check("rename")
        if not name.strip():
            raise InvalidNameError("the search name is empty")
        row = self._row(search_id)
        self.rows[search_id] = replace(row, name=name.strip())

    def delete(self, search_id: int) -> None:
        self._check("delete")
        self._row(search_id)
        del self.rows[search_id]

    def touch(self, search_id: int) -> None:
        self._check("touch")
        row = self._row(search_id)
        self.rows[search_id] = replace(row, last_used_at=row.last_used_at + timedelta(hours=1))

    def _row(self, search_id: int) -> SavedSearch:
        if search_id not in self.rows:
            raise SavedSearchNotFoundError("saved search not found")
        return self.rows[search_id]


class Harness:
    """The view models under test, wired to fakes."""

    def __init__(self, *, exists: bool = True, runner: Runner = sync_runner) -> None:
        self.service = FakeSavedService()
        self.search_service = FakeSearchService(total=3)
        self.search = SearchViewModel(
            service=self.search_service,
            status=FakeStatusSource(),
            index_exists=lambda: exists,
            catalog=english_catalog(),
            runner=sync_runner,
            recent=self.service,
        )
        self.saved = SavedSearchesViewModel(
            service=self.service,
            search=self.search,
            index_exists=lambda: exists,
            runner=runner,
        )


def _set_up_search(search: SearchViewModel) -> None:
    search.set_query("tong tien")
    search.set_mode(SearchMode.EXACT)
    search.set_types((FileKind.PDF, FileKind.DOCX))
    search.set_folder(Path("Contracts"))
    search.set_dates(date(2024, 1, 1), date(2024, 12, 31))


# --- lists ------------------------------------------------------------------------------------
def test_refresh_reads_both_lists() -> None:
    harness = Harness()
    harness.service.save("Thue", "thue", SearchMode.NORMAL, FILTERS)
    harness.service.record_recent("hop dong", SearchMode.FUZZY, None)

    harness.saved.refresh()

    assert [item.name for item in harness.saved.saved] == ["Thue"]
    assert [item.query for item in harness.saved.recent] == ["hop dong"]
    assert harness.saved.error is None


def test_no_index_means_empty_lists_and_no_service_call() -> None:
    harness = Harness(exists=False)
    harness.service.save("Thue", "thue", SearchMode.NORMAL, None)
    harness.service.calls.clear()

    harness.saved.refresh()

    assert harness.saved.saved == ()
    assert harness.saved.recent == ()
    assert harness.service.calls == []


def test_a_recorded_search_appears_in_recent_after_a_search_runs() -> None:
    harness = Harness()
    harness.search.set_query("bien ban")

    harness.search.run()

    assert [item.query for item in harness.saved.recent] == ["bien ban"]
    assert harness.saved.recent[0].kind is SavedSearchKind.RECENT


def test_a_blank_search_is_not_recorded() -> None:
    harness = Harness()
    harness.search.set_query("   ")

    harness.search.run()

    assert "record_recent" not in harness.service.calls


def test_a_failed_recent_recording_does_not_break_the_search() -> None:
    harness = Harness()
    harness.search.set_query("bien ban")
    harness.service.fail_with = IndexDatabaseError("cannot write")

    harness.search.run()

    assert harness.search.error is None
    assert harness.search.total == 3


def test_a_failing_list_sets_the_error_key() -> None:
    harness = Harness()
    harness.service.fail_with = IndexDatabaseError("cannot read")

    harness.saved.refresh()

    assert harness.saved.error == ERROR_SAVED
    assert harness.saved.saved == ()


# --- save -------------------------------------------------------------------------------------
def test_save_current_stores_the_query_mode_and_filters_of_the_controls() -> None:
    harness = Harness()
    _set_up_search(harness.search)

    harness.saved.save_current("Hop dong 2024")

    (saved,) = harness.saved.saved
    assert saved.name == "Hop dong 2024"
    assert saved.query == "tong tien"
    assert saved.mode is SearchMode.EXACT
    assert saved.filters == FilterSpec(
        folder="Contracts",
        kinds=("pdf", "docx"),
        modified_from=date(2024, 1, 1),
        modified_to=date(2024, 12, 31),
    )
    assert harness.saved.error is None


@pytest.mark.parametrize("name", ["", "   "])
def test_save_with_a_blank_name_sets_the_name_error(name: str) -> None:
    harness = Harness()
    _set_up_search(harness.search)

    harness.saved.save_current(name)

    assert harness.saved.error == ERROR_NAME
    assert harness.saved.saved == ()


def test_save_without_a_query_sets_the_empty_error() -> None:
    harness = Harness()

    harness.saved.save_current("Named")

    assert harness.saved.error == ERROR_EMPTY
    assert harness.saved.saved == ()


def test_save_is_deferred_to_the_runner() -> None:
    runner = DeferredRunner()
    harness = Harness(runner=runner)
    _set_up_search(harness.search)

    harness.saved.save_current("Later")

    assert harness.service.rows == {}
    assert len(runner.jobs) == 1
    while runner.jobs:
        runner.run_at(0)
    assert [item.name for item in harness.saved.saved] == ["Later"]


# --- rename and delete ------------------------------------------------------------------------
def test_rename_shows_the_new_name() -> None:
    harness = Harness()
    harness.service.save("Old", "old query", SearchMode.NORMAL, None)
    harness.saved.refresh()
    search_id = harness.saved.saved[0].id

    harness.saved.rename(search_id, "New")

    assert [item.name for item in harness.saved.saved] == ["New"]
    assert harness.saved.error is None


def test_rename_to_a_blank_name_sets_the_name_error() -> None:
    harness = Harness()
    harness.service.save("Keep", "keep query", SearchMode.NORMAL, None)
    harness.saved.refresh()

    harness.saved.rename(harness.saved.saved[0].id, "  ")

    assert harness.saved.error == ERROR_NAME
    assert [item.name for item in harness.saved.saved] == ["Keep"]


def test_rename_of_an_unknown_id_sets_the_missing_error() -> None:
    harness = Harness()

    harness.saved.rename(4242, "Anything")

    assert harness.saved.error == ERROR_MISSING


def test_delete_removes_the_search_from_its_list() -> None:
    harness = Harness()
    harness.service.save("Drop", "drop query", SearchMode.NORMAL, None)
    harness.saved.refresh()

    harness.saved.delete(harness.saved.saved[0].id)

    assert harness.saved.saved == ()
    assert harness.saved.error is None


def test_delete_of_an_unknown_id_is_a_clean_error() -> None:
    harness = Harness()

    harness.saved.delete(4242)

    assert harness.saved.error == ERROR_MISSING


def test_an_unexpected_service_error_is_shown_as_a_saved_search_error() -> None:
    harness = Harness()
    harness.service.save("Keep", "keep query", SearchMode.NORMAL, None)
    harness.saved.refresh()
    harness.service.fail_with = DocSearchError("database busy")

    harness.saved.delete(harness.saved.saved[0].id)

    assert harness.saved.error == ERROR_SAVED


# --- rerun ------------------------------------------------------------------------------------
def test_rerun_sets_the_search_state_and_runs_it() -> None:
    harness = Harness()
    harness.service.save("Hop dong", "tong tien", SearchMode.EXACT, FILTERS)
    harness.saved.refresh()
    search_id = harness.saved.saved[0].id
    search_calls_before = len(harness.search_service.calls)

    harness.saved.rerun(search_id)

    assert harness.search.query == "tong tien"
    assert harness.search.mode is SearchMode.EXACT
    assert harness.search.types == frozenset({FileKind.PDF, FileKind.DOCX})
    assert harness.search.folder == Path("Contracts")
    assert harness.search.date_from == date(2024, 1, 1)
    assert harness.search.date_to == date(2024, 12, 31)
    assert harness.search.active_request == SearchRequest(
        text="tong tien", mode=SearchMode.EXACT, filters=FILTERS
    )
    assert len(harness.search_service.calls) == search_calls_before + 1
    assert harness.search_service.calls[-1].text == "tong tien"
    assert harness.search_service.calls[-1].mode is SearchMode.EXACT


def test_rerun_marks_the_search_as_used() -> None:
    harness = Harness()
    harness.service.save("Hop dong", "tong tien", SearchMode.NORMAL, None)
    harness.saved.refresh()
    search_id = harness.saved.saved[0].id
    before = harness.service.rows[search_id].last_used_at

    harness.saved.rerun(search_id)

    assert harness.service.rows[search_id].last_used_at > before
    assert "touch" in harness.service.calls


def test_rerun_of_a_recent_search_restores_its_filters() -> None:
    harness = Harness()
    _set_up_search(harness.search)
    harness.search.run()
    harness.search.set_query("something else")
    harness.saved.refresh()
    (recent,) = harness.saved.recent

    harness.saved.rerun(recent.id)

    assert harness.search.query == "tong tien"
    assert harness.search.active_request is not None
    assert harness.search.active_request.filters == FILTERS


def test_rerun_of_an_unknown_id_sets_the_missing_error_and_searches_nothing() -> None:
    harness = Harness()
    calls_before = len(harness.search_service.calls)

    harness.saved.rerun(4242)

    assert harness.saved.error == ERROR_MISSING
    assert len(harness.search_service.calls) == calls_before


def test_rerun_of_a_search_deleted_elsewhere_sets_the_missing_error() -> None:
    harness = Harness()
    harness.service.save("Gone", "gone query", SearchMode.NORMAL, None)
    harness.saved.refresh()
    search_id = harness.saved.saved[0].id
    del harness.service.rows[search_id]

    harness.saved.rerun(search_id)

    assert harness.saved.error == ERROR_MISSING


def test_typing_does_not_read_the_lists() -> None:
    harness = Harness()
    harness.service.calls.clear()

    harness.search.set_query("typing")
    harness.search.set_mode(SearchMode.FUZZY)

    assert harness.service.calls == []


def test_changes_notify_subscribers() -> None:
    harness = Harness()
    seen: list[int] = []
    harness.saved.subscribe(lambda: seen.append(1))

    harness.saved.save_current("Nothing typed")

    assert seen
