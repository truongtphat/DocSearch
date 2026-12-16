"""Search options in the search and saved-search view models (M11-T07). No Qt.

Fictional texts and paths only. The clock is fixed: today is 2026-05-15.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.saved_search import SavedSearch, SavedSearchKind
from docsearch.domain.search_spec import Period, SearchOptions, SortOrder
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_options import (
    TIP_CONTAINS_ACCENTS,
    OptionsState,
)
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)

pytestmark = pytest.mark.gui

TODAY = date(2026, 5, 15)
_NO_OPTIONS = SearchOptions()
START = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
MIXED = SearchOptions(match=MatchType.ANY, sort=SortOrder.NEWEST, period=Period.LAST_QUARTER)


class RecordingRecorder:
    """Stores the arguments of every recent search it is given."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, SearchMode, FilterSpec | None, SearchOptions]] = []

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> None:
        self.calls.append((query, mode, filters, options))


class FakeSavedService:
    """In-memory saved and recent searches. ``save`` keeps the options it was given."""

    def __init__(self, entries: tuple[SavedSearch, ...] = ()) -> None:
        self.entries = entries
        self.saved_options: list[SearchOptions] = []

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> None:
        """Not used by these tests."""

    def save(
        self,
        name: str,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> int:
        self.saved_options.append(options)
        return 1

    def list(self, kind: SavedSearchKind) -> tuple[SavedSearch, ...]:
        return tuple(entry for entry in self.entries if entry.kind is kind)

    def rename(self, search_id: int, name: str) -> None:
        """Not used by these tests."""

    def delete(self, search_id: int) -> None:
        """Not used by these tests."""

    def touch(self, search_id: int) -> None:
        """Not used by these tests."""


def _vm(
    service: FakeSearchService | None = None,
    *,
    recent: RecordingRecorder | None = None,
    grouped: bool = False,
) -> SearchViewModel:
    return SearchViewModel(
        service=service or FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=sync_runner,
        recent=recent,
        grouped=grouped,
        today=lambda: TODAY,
    )


def _saved_entry(options: SearchOptions) -> SavedSearch:
    return SavedSearch(
        id=7,
        name="Hop dong",
        kind=SavedSearchKind.SAVED,
        query="tong tien",
        mode=SearchMode.NORMAL,
        filters=FilterSpec(),
        created_at=START,
        last_used_at=START,
        options=options,
    )


def test_a_period_sets_the_dates_of_its_quarter() -> None:
    vm = _vm()
    vm.set_period(Period.LAST_QUARTER)
    assert vm.date_from == date(2026, 1, 1)
    assert vm.date_to == date(2026, 3, 31)
    assert vm.period is Period.LAST_QUARTER


def test_typing_dates_clears_the_period() -> None:
    vm = _vm()
    vm.set_period(Period.LAST_QUARTER)
    vm.set_dates(date(2026, 2, 1), date(2026, 2, 28))
    assert vm.period is None
    assert (vm.date_from, vm.date_to) == (date(2026, 2, 1), date(2026, 2, 28))


def test_clearing_the_period_clears_both_dates() -> None:
    vm = _vm()
    vm.set_period(Period.THIS_YEAR)
    vm.set_period(None)
    assert vm.period is None
    assert vm.date_from is None
    assert vm.date_to is None


def test_any_word_while_fuzzy_gives_normal_mode() -> None:
    vm = _vm()
    vm.set_fuzzy(True)
    vm.set_match(MatchType.ANY)
    assert vm.mode is SearchMode.NORMAL
    assert vm.match is MatchType.ANY


def test_contains_while_exact_gives_normal_mode() -> None:
    vm = _vm()
    vm.set_accents(True)
    vm.set_match(MatchType.CONTAINS)
    assert vm.mode is SearchMode.NORMAL


def test_a_phrase_while_exact_keeps_exact_mode() -> None:
    vm = _vm()
    vm.set_accents(True)
    vm.set_match(MatchType.PHRASE)
    assert vm.mode is SearchMode.EXACT


def test_accents_on_gives_exact_and_off_gives_normal_only_from_exact() -> None:
    vm = _vm()
    vm.set_accents(True)
    assert vm.mode is SearchMode.EXACT
    vm.set_accents(False)
    assert vm.mode is SearchMode.NORMAL
    vm.set_fuzzy(True)
    vm.set_accents(False)
    assert vm.mode is SearchMode.FUZZY


def test_badge_and_filtered_text_describe_a_mixed_state() -> None:
    vm = _vm()
    vm.set_match(MatchType.ANY)
    vm.set_period(Period.LAST_QUARTER)
    vm.set_sort(SortOrder.NEWEST)
    assert vm.options_count == 3
    assert vm.filtered_text == "Filtered: Any word · Last quarter · Newest first"


def test_defaults_have_no_badge_and_no_filtered_text() -> None:
    vm = _vm()
    assert vm.options_count == 0
    assert vm.filtered_text is None


def test_the_view_model_reports_the_disabled_controls() -> None:
    vm = _vm()
    vm.set_match(MatchType.CONTAINS)
    assert vm.disabled.accents == TIP_CONTAINS_ACCENTS


def test_reset_all_gives_the_defaults_and_keeps_query_and_grouping() -> None:
    service = FakeSearchService()
    vm = _vm(service, grouped=True)
    vm.set_query("tong tien")
    vm.set_match(MatchType.ANY)
    vm.set_mode(SearchMode.EXACT)
    vm.set_period(Period.THIS_YEAR)
    vm.set_types([FileKind.PDF])
    vm.set_folder(Path("Contracts"))
    vm.set_sort(SortOrder.OLDEST)
    assert vm.options_count > 0

    vm.reset_all()

    assert vm.options_state == OptionsState()
    assert vm.options_count == 0
    assert vm.filtered_text is None
    assert vm.grouped is True
    assert vm.query == "tong tien"
    assert vm.pending is True
    assert service.calls == []
    assert service.file_calls == []


def test_run_sends_match_sort_and_period_to_search() -> None:
    service = FakeSearchService()
    vm = _vm(service)
    vm.set_query("tong tien")
    vm.set_match(MatchType.ANY)
    vm.set_sort(SortOrder.NEWEST)
    vm.set_period(Period.LAST_QUARTER)
    vm.run()
    (call,) = service.calls
    assert call.match is MatchType.ANY
    assert call.sort is SortOrder.NEWEST
    assert call.period is Period.LAST_QUARTER


def test_run_sends_the_options_to_grouped_search() -> None:
    service = FakeSearchService()
    vm = _vm(service, grouped=True)
    vm.set_query("tong tien")
    vm.set_match(MatchType.ANY)
    vm.set_sort(SortOrder.NEWEST)
    vm.set_period(Period.LAST_QUARTER)
    vm.run()
    (call,) = service.file_calls
    assert (call.match, call.sort, call.period) == (
        MatchType.ANY,
        SortOrder.NEWEST,
        Period.LAST_QUARTER,
    )


def test_the_recent_recorder_receives_the_options() -> None:
    recorder = RecordingRecorder()
    vm = _vm(recent=recorder)
    vm.set_query("tong tien")
    vm.set_match(MatchType.ANY)
    vm.set_sort(SortOrder.NEWEST)
    vm.set_period(Period.LAST_QUARTER)
    vm.run()
    ((query, _mode, _filters, options),) = recorder.calls
    assert query == "tong tien"
    assert options == MIXED


def test_save_current_passes_the_options_to_the_service() -> None:
    service = FakeSavedService()
    search = _vm()
    search.set_query("tong tien")
    search.set_match(MatchType.ANY)
    search.set_sort(SortOrder.NEWEST)
    search.set_period(Period.LAST_QUARTER)
    saved = SavedSearchesViewModel(
        service=service, search=search, index_exists=lambda: True, runner=sync_runner
    )

    saved.save_current("Hop dong 2026")

    assert service.saved_options == [MIXED]


def test_rerun_restores_the_options_and_today_s_last_quarter() -> None:
    service = FakeSavedService((_saved_entry(MIXED),))
    search = _vm()
    saved = SavedSearchesViewModel(
        service=service, search=search, index_exists=lambda: True, runner=sync_runner
    )
    saved.refresh()

    saved.rerun(7)

    assert search.match is MatchType.ANY
    assert search.sort is SortOrder.NEWEST
    assert search.period is Period.LAST_QUARTER
    assert search.date_from == date(2026, 1, 1)
    assert search.date_to == date(2026, 3, 31)
    assert search.query == "tong tien"


def test_default_is_the_phrase_with_no_badge_and_ocr_typos_enabled() -> None:
    vm = _vm()
    assert vm.match is MatchType.PHRASE
    assert vm.options_count == 0
    assert vm.filtered_text is None
    assert vm.disabled.ocr_typos is None


def test_all_words_is_one_changed_option() -> None:
    vm = _vm()
    vm.set_match(MatchType.ALL)
    assert vm.options_count == 1
    assert vm.filtered_text == "Filtered: All words"


def test_choosing_ocr_typos_switches_to_all_words_and_back_keeps_it() -> None:
    vm = _vm()
    vm.set_fuzzy(True)
    assert (vm.mode, vm.match) == (SearchMode.FUZZY, MatchType.ALL)
    vm.set_fuzzy(False)
    assert (vm.mode, vm.match) == (SearchMode.NORMAL, MatchType.ALL)
