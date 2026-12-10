"""Search view model: browse of files by filters with no words (M11-T13). No Qt.

The fake service answers browses from ``browse_total``. Paths are fictional.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import Period, SearchOptions, SortOrder
from docsearch.gui.viewmodels.result_model import PAGE_SIZE
from docsearch.gui.viewmodels.search_contract import Runner
from docsearch.gui.viewmodels.search_vm import ERROR_SEARCH, SearchViewModel
from docsearch.search.query import FilterSpec, SearchMode
from tests.gui.search_fakes import (
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    sync_runner,
)

pytestmark = pytest.mark.gui

FOLDER = Path("Contracts")
_NO_OPTIONS = SearchOptions()


class FakeRecorder:
    """Keeps the recent searches the view model hands over."""

    def __init__(self) -> None:
        self.recorded: list[str] = []

    def record_recent(
        self,
        query: str,
        mode: SearchMode,
        filters: FilterSpec | None,
        options: SearchOptions = _NO_OPTIONS,
    ) -> None:
        self.recorded.append(query)


def _vm(
    service: FakeSearchService | None = None,
    *,
    runner: Runner = sync_runner,
    recent: FakeRecorder | None = None,
    grouped: bool = False,
) -> SearchViewModel:
    return SearchViewModel(
        service=service or FakeSearchService(browse_total=3),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=english_catalog(),
        runner=runner,
        recent=recent,
        grouped=grouped,
        today=lambda: date(2024, 10, 15),
    )


def test_blank_query_with_dates_browses_the_files_in_those_dates() -> None:
    service = FakeSearchService(browse_total=3)
    vm = _vm(service)
    vm.set_dates(date(2024, 1, 1), date(2024, 3, 31))

    vm.run()

    call = service.browse_calls[-1]
    assert call.filters is not None
    assert call.filters.modified_from == date(2024, 1, 1)
    assert call.filters.modified_to == date(2024, 3, 31)
    assert service.calls == []
    assert vm.showing_browse is True
    assert vm.total == 3
    assert vm.showing_groups is False


def test_blank_query_with_a_type_browses_that_type() -> None:
    service = FakeSearchService(browse_total=2)
    vm = _vm(service)
    vm.set_types({FileKind.PDF})

    vm.run()

    call = service.browse_calls[-1]
    assert call.filters is not None
    assert call.filters.kinds == ("pdf",)
    assert vm.showing_browse is True
    assert vm.total == 2


def test_blank_query_with_a_folder_browses_that_folder() -> None:
    service = FakeSearchService(browse_total=1)
    vm = _vm(service)
    vm.set_folder(FOLDER)

    vm.run()

    call = service.browse_calls[-1]
    assert call.filters is not None
    assert call.filters.folder == str(FOLDER)
    assert vm.showing_browse is True


def test_blank_query_with_a_period_browses_the_period_days() -> None:
    service = FakeSearchService(browse_total=4)
    vm = _vm(service)
    vm.set_period(Period.THIS_YEAR)

    vm.run()

    call = service.browse_calls[-1]
    assert call.period is Period.THIS_YEAR
    assert call.filters is not None
    assert call.filters.modified_from is not None
    assert vm.showing_browse is True
    assert vm.total == 4


def test_blank_query_without_a_filter_clears_the_list() -> None:
    service = FakeSearchService(browse_total=3)
    vm = _vm(service)
    vm.run()
    vm.set_query("")

    vm.run()

    assert service.browse_calls == []
    assert service.calls == []
    assert vm.showing_browse is False
    assert vm.total == 0


def test_sort_oldest_is_passed_to_the_browse() -> None:
    service = FakeSearchService(browse_total=3)
    vm = _vm(service)
    vm.set_types({FileKind.DOCX})
    vm.set_sort(SortOrder.OLDEST)

    vm.run()

    assert service.browse_calls[-1].sort is SortOrder.OLDEST


def test_grouped_list_still_browses_flat() -> None:
    service = FakeSearchService(browse_total=3)
    vm = _vm(service, grouped=True)
    vm.set_types({FileKind.PDF})

    vm.run()

    assert service.file_calls == []
    assert service.browse_calls
    assert vm.showing_browse is True
    assert vm.showing_groups is False


def test_typed_inline_filter_query_browses_through_is_browse() -> None:
    service = FakeSearchService(browse_total=2)
    vm = _vm(service)
    vm.set_query("type:pdf")

    vm.run()

    assert service.calls == []
    assert service.browse_calls[-1].text == "type:pdf"
    assert vm.showing_browse is True
    assert vm.total == 2


def test_typed_words_query_is_a_search_and_not_a_browse() -> None:
    service = FakeSearchService(total=3, browse_total=3)
    vm = _vm(service)
    vm.set_query("hop dong")

    vm.run()

    assert [call.text for call in service.calls] == ["hop dong"]
    assert service.browse_calls == []
    assert vm.showing_browse is False


def test_page_two_of_a_browse_loads_with_browse_hits() -> None:
    service = FakeSearchService(browse_total=PAGE_SIZE + 2)
    vm = _vm(service)
    vm.set_types({FileKind.PDF})
    vm.run()

    assert vm.results.hit_at(PAGE_SIZE + 1) is None
    assert vm.results.hit_at(PAGE_SIZE + 1) is not None

    assert [call.page for call in service.browse_calls] == [1, 2]
    assert service.calls == []


def test_a_blank_query_browse_is_not_recorded_as_recent() -> None:
    recorder = FakeRecorder()
    vm = _vm(FakeSearchService(browse_total=3), recent=recorder)
    vm.set_types({FileKind.PDF})

    vm.run()

    assert vm.showing_browse is True
    assert recorder.recorded == []


def test_a_typed_inline_filter_browse_is_recorded_as_recent() -> None:
    recorder = FakeRecorder()
    vm = _vm(FakeSearchService(browse_total=3), recent=recorder)
    vm.set_query("type:pdf")

    vm.run()

    assert recorder.recorded == ["type:pdf"]


def test_a_browse_that_fails_shows_the_search_error_and_no_list() -> None:
    service = FakeSearchService(browse_total=3, error=DocSearchError("cannot open"))
    vm = _vm(service)
    vm.set_types({FileKind.PDF})

    vm.run()

    assert vm.error == ERROR_SEARCH
    assert vm.showing_browse is False
    assert vm.total == 0
