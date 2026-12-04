"""The problem list's view model (M5-T07): paging, Retry, stale reads. No Qt.

The service is a fake that counts its calls; the rows are synthetic (HD_mau_NNN.pdf).
"""

from __future__ import annotations

from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FailureReason
from docsearch.domain.status import Problem
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from tests.gui.search_fakes import DeferredRunner, sync_runner

ROWS = 1000
FOLDER = Path("Synthetic")


def _problems(count: int) -> list[Problem]:
    return [
        Problem(
            file_id=number, path=FOLDER / f"HD_mau_{number:03}.pdf", reason=FailureReason.LOCKED
        )
        for number in range(1, count + 1)
    ]


class FakeProblemService:
    """Holds a list of problems; records every read, retry and retry-all."""

    def __init__(self, rows: list[Problem]) -> None:
        self.rows = rows
        self.read_calls: list[tuple[int, int]] = []
        self.retried: list[int] = []
        self.retry_all_calls = 0
        self.fail_next_read = False

    def problems(self, limit: int, offset: int) -> tuple[Problem, ...]:
        self.read_calls.append((limit, offset))
        if self.fail_next_read:
            self.fail_next_read = False
            raise DocSearchError("synthetic failure")
        return tuple(self.rows[offset : offset + limit])

    def problem_count(self) -> int:
        return len(self.rows)

    def retry(self, file_id: int) -> None:
        self.retried.append(file_id)

    def retry_all(self) -> int:
        self.retry_all_calls += 1
        return len(self.rows)


def test_only_one_page_of_a_thousand_rows_is_read() -> None:
    service = FakeProblemService(_problems(ROWS))
    vm = ProblemsViewModel(service, runner=sync_runner)

    vm.refresh()

    assert service.read_calls == [(50, 0)]
    assert len(vm.current.rows) == 50
    assert vm.current.total == ROWS
    assert vm.current.page_count == 20


def test_next_and_previous_move_one_page_and_stop_at_the_ends() -> None:
    service = FakeProblemService(_problems(120))
    vm = ProblemsViewModel(service, runner=sync_runner, page_size=50)
    vm.refresh()

    vm.previous_page()
    vm.next_page()
    vm.next_page()
    vm.next_page()

    assert service.read_calls == [(50, 0), (50, 50), (50, 100)]
    assert vm.current.page == 2
    assert [row.file_id for row in vm.current.rows] == list(range(101, 121))


def test_the_page_is_clamped_when_rows_disappear_meanwhile() -> None:
    rows = _problems(120)
    service = FakeProblemService(rows)
    vm = ProblemsViewModel(service, runner=sync_runner, page_size=50)
    vm.refresh()
    vm.next_page()
    vm.next_page()
    del rows[50:]

    vm.refresh()

    assert vm.current.page == 0
    assert vm.current.page_count == 1
    assert len(vm.current.rows) == 50


def test_an_empty_list_is_one_empty_page() -> None:
    vm = ProblemsViewModel(FakeProblemService([]), runner=sync_runner)

    vm.refresh()

    assert vm.current.rows == ()
    assert vm.current.total == 0
    assert vm.current.page_count == 1


def test_retry_requeues_the_file_and_shows_the_page_again() -> None:
    service = FakeProblemService(_problems(3))
    vm = ProblemsViewModel(service, runner=sync_runner)

    vm.retry(2)

    assert service.retried == [2]
    assert service.read_calls[-1] == (50, 0)


def test_retry_all_calls_the_service_once_and_shows_the_page_again() -> None:
    service = FakeProblemService(_problems(3))
    vm = ProblemsViewModel(service, runner=sync_runner)

    vm.retry_all()

    assert service.retry_all_calls == 1
    assert service.read_calls[-1] == (50, 0)


def test_a_failed_read_keeps_the_page_on_screen() -> None:
    service = FakeProblemService(_problems(3))
    vm = ProblemsViewModel(service, runner=sync_runner)
    vm.refresh()
    before = vm.current
    service.fail_next_read = True

    vm.refresh()

    assert vm.current is before


def test_a_read_that_finishes_after_a_newer_one_is_dropped() -> None:
    runner = DeferredRunner()
    service = FakeProblemService(_problems(120))
    vm = ProblemsViewModel(service, runner=runner, page_size=50)
    vm.refresh()
    runner.run_at(0)  # page 1 is on screen, with 120 rows in the list
    vm.refresh()  # job for page 1 (older)
    vm.next_page()  # job for page 2 (newer)

    runner.run_at(1)  # the newer one finishes first
    runner.run_at(0)  # the older one arrives last and is dropped

    assert vm.current.page == 1  # zero-based: the second page, rows 51 to 100
    assert vm.current.rows[0].file_id == 51
