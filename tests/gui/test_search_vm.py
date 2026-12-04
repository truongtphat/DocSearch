"""Search view model: modes, filters, errors, stale results, the banner (M5-T03). No Qt."""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.domain.status import StatusReport
from docsearch.gui.viewmodels.result_model import PAGE_SIZE
from docsearch.gui.viewmodels.search_vm import ERROR_QUERY, ERROR_SEARCH, Runner, SearchViewModel
from docsearch.search.query import FilterSpec, QueryError, SearchMode
from tests.gui.search_fakes import (
    FICTIONAL_FOLDER,
    DeferredRunner,
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    incomplete_report,
    sync_runner,
)

pytestmark = pytest.mark.gui


def _vm(
    service: FakeSearchService | None = None,
    *,
    status: FakeStatusSource | None = None,
    exists: bool = True,
    runner: Runner = sync_runner,
) -> SearchViewModel:
    return SearchViewModel(
        service=service or FakeSearchService(),
        status=status or FakeStatusSource(),
        index_exists=lambda: exists,
        catalog=english_catalog(),
        runner=runner,
    )


@pytest.mark.parametrize("mode", list(SearchMode))
def test_every_mode_is_passed_to_the_service(mode: SearchMode) -> None:
    service = FakeSearchService()
    vm = _vm(service)
    vm.set_mode(mode)
    vm.set_query("tong tien")

    vm.run()

    assert service.calls[-1].mode is mode
    assert service.calls[-1].text == "tong tien"


@pytest.mark.parametrize(
    ("kinds", "expected"),
    [
        ({FileKind.PDF}, ("pdf",)),
        ({FileKind.DOCX, FileKind.DOC}, ("docx", "doc")),
        (set(), ()),
    ],
)
def test_type_filter_is_passed_exactly(kinds: set[FileKind], expected: tuple[str, ...]) -> None:
    service = FakeSearchService()
    vm = _vm(service)
    vm.set_query("hop dong")
    vm.set_types(kinds)

    vm.run()

    filters = service.calls[-1].filters
    assert (filters.kinds if filters is not None else ()) == expected


def test_folder_and_dates_are_passed_exactly() -> None:
    service = FakeSearchService()
    vm = _vm(service)
    vm.set_query("hop dong")
    vm.set_folder(FICTIONAL_FOLDER)
    vm.set_dates(date(2024, 1, 1), date(2024, 3, 31))

    vm.run()

    assert service.calls[-1].filters == FilterSpec(
        folder=str(FICTIONAL_FOLDER),
        kinds=(),
        modified_from=date(2024, 1, 1),
        modified_to=date(2024, 3, 31),
    )


def test_no_filter_sends_no_filter_spec() -> None:
    service = FakeSearchService()
    vm = _vm(service)
    vm.set_query("hop dong")

    vm.run()

    assert service.calls[-1].filters is None
    assert service.calls[-1].page_size == PAGE_SIZE


def test_typed_query_is_kept_as_typed() -> None:
    service = FakeSearchService()
    vm = _vm(service)
    text = "Hợp đồng mua bán"
    vm.set_query(text)

    vm.run()

    assert service.calls[-1].text == text


def test_empty_query_clears_results_and_does_not_search() -> None:
    service = FakeSearchService(total=3)
    vm = _vm(service)
    vm.set_query("hop dong")
    vm.run()
    assert vm.total == 3

    vm.set_query("   ")
    vm.run()

    assert vm.total == 0
    assert len(service.calls) == 1


def test_query_error_becomes_an_error_key_not_an_exception() -> None:
    vm = _vm(FakeSearchService(error=QueryError("bad filter")))
    vm.set_query("type:xls")

    vm.run()

    assert vm.error == ERROR_QUERY
    assert vm.total == 0
    assert not vm.busy


def test_other_search_errors_become_the_search_error_key() -> None:
    vm = _vm(FakeSearchService(error=DocSearchError("cannot open")))
    vm.set_query("hop dong")

    vm.run()

    assert vm.error == ERROR_SEARCH


def test_a_superseded_result_is_ignored() -> None:
    runner = DeferredRunner()
    service = FakeSearchService(total=7)
    vm = _vm(service, runner=runner)
    vm.set_query("first")
    vm.run()
    vm.set_query("second")
    vm.run()

    runner.run_at(1)  # the second search (7 hits) arrives first
    service.total = 5
    runner.run_at(0)  # the first search (5 hits) arrives late and must be dropped

    assert [call.text for call in service.calls] == ["second", "first"]
    assert vm.total == 7
    assert vm.query == "second"


def test_pending_is_set_by_input_and_cleared_by_run() -> None:
    vm = _vm()

    vm.set_query("hop dong")
    assert vm.pending

    vm.run()
    assert not vm.pending


def test_banner_appears_while_ocr_has_pages_left() -> None:
    vm = _vm(status=FakeStatusSource(incomplete_report(pending_files=2)))

    vm.refresh_summary()

    assert vm.incomplete_count == 2
    assert vm.incomplete_banner == (
        "Index incomplete: 2 files are not fully read yet, so some text may be missing "
        "from the results."
    )


def test_no_banner_when_ocr_is_finished() -> None:
    vm = _vm(status=FakeStatusSource(StatusReport(indexed=True)))

    vm.refresh_summary()

    assert vm.incomplete_banner is None
    assert vm.corpus is not None
    assert (vm.corpus.files, vm.corpus.pages) == (5, 50)


def test_banner_follows_the_language() -> None:
    catalog = english_catalog()
    vm = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(incomplete_report(pending_files=1)),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    vm.refresh_summary()
    catalog.set_language("vi")

    assert vm.incomplete_banner is not None
    assert vm.incomplete_banner.startswith("Chỉ mục chưa đầy đủ")


def test_nothing_is_searched_or_created_when_there_is_no_index() -> None:
    service = FakeSearchService()
    vm = _vm(service, exists=False)
    vm.set_query("hop dong")

    vm.run()
    vm.refresh_summary()

    assert service.calls == []
    assert vm.corpus is None
    assert vm.total == 0


def test_a_failed_page_is_reported_and_asked_again_when_shown() -> None:
    service = FakeSearchService(total=250)
    vm = _vm(service)
    vm.set_query("hop dong")
    vm.run()
    service.error = DocSearchError("cannot open")

    assert vm.results.hit_at(150) is None
    assert vm.error == ERROR_SEARCH

    service.error = None
    assert vm.results.hit_at(150) is None  # asked again; the fake answers at once
    assert vm.results.hit_at(150) is not None
    assert [call.page for call in service.calls] == [1, 2, 2]


def test_only_the_pages_shown_are_fetched_from_ten_thousand_hits() -> None:
    service = FakeSearchService(total=10_000)
    vm = _vm(service)
    vm.set_query("hop dong")
    vm.run()

    assert vm.total == 10_000
    assert vm.results.hit_at(5_000) is None  # page 51 is asked for and arrives at once
    assert vm.results.hit_at(5_000) is not None
    assert vm.results.hit_at(5_001) is not None

    assert [call.page for call in service.calls] == [1, 51]
    assert all(call.page_size == PAGE_SIZE for call in service.calls)
