"""The shell's status read runs through the runner, never on the UI thread (M5-T07). No Qt.

The fake status service counts its reads. Deferred jobs show that a poll never doubles and that
the view model waits for the worker before it changes its state.
"""

from __future__ import annotations

from collections.abc import Callable

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.shell_vm import CachedStatus, ShellViewModel
from docsearch.jobs.control import OcrRunState
from docsearch.services.daemon import DaemonState
from tests.gui.search_fakes import DeferredRunner


class FakeStatus:
    """Reads, pauses and resumes; the report changes with the pause."""

    def __init__(self, reads_fail: bool = False) -> None:
        self.reads = 0
        self.pauses: list[str] = []
        self.paused = False
        self.reads_fail = reads_fail

    def snapshot(self) -> StatusReport:
        self.reads += 1
        if self.reads_fail:
            raise DocSearchError("synthetic read failure")
        return StatusReport(
            indexed=True,
            files_by_state={FileState.OCR_PENDING: 2},
            ocr=OcrProgress(total=4, done=1, paused=self.paused),
        )

    def pause_ocr(self) -> OcrRunState:
        self.pauses.append("pause")
        self.paused = True
        return OcrRunState.PAUSED

    def resume_ocr(self) -> OcrRunState:
        self.pauses.append("resume")
        self.paused = False
        return OcrRunState.RUN


def _indexer(state: Callable[[], DaemonState] = lambda: DaemonState.RUNNING) -> IndexerProcess:
    return IndexerProcess(
        launcher=lambda _args: _NeverEnds(),
        state=state,
        stop=lambda: None,
        sleep=lambda _seconds: None,
        clock=lambda: 0.0,
    )


class _NeverEnds:
    def poll(self) -> int | None:
        return None

    def terminate(self) -> None:
        """Not needed by these tests."""


def test_poll_reads_through_the_runner_and_is_not_doubled() -> None:
    runner = DeferredRunner()
    status = FakeStatus()
    shell = ShellViewModel(status=status, indexer=_indexer(), runner=runner)  # type: ignore[arg-type]  # duck-typed fake of StatusService

    shell.poll()
    shell.poll()

    assert status.reads == 0  # nothing was read on this thread
    assert len(runner.jobs) == 1
    runner.run_at(0)
    assert status.reads == 1
    assert shell.state.status.ocr.total == 4
    shell.poll()
    assert len(runner.jobs) == 1


def test_a_failed_read_keeps_the_last_state_and_polling_goes_on() -> None:
    status = FakeStatus(reads_fail=True)
    runner = DeferredRunner()
    shell = ShellViewModel(status=status, indexer=_indexer(), runner=runner)  # type: ignore[arg-type]  # duck-typed fake of StatusService
    before = shell.state

    shell.poll()
    runner.run_at(0)

    assert shell.state is before
    status.reads_fail = False
    shell.poll()
    runner.run_at(0)
    assert shell.state.status.indexed is True


def test_pause_runs_on_the_runner_and_then_polls_again() -> None:
    status = FakeStatus()
    runner = DeferredRunner()
    shell = ShellViewModel(status=status, indexer=_indexer(), runner=runner)  # type: ignore[arg-type]  # duck-typed fake of StatusService

    shell.pause_ocr()
    assert status.pauses == []
    runner.run_at(0)

    assert status.pauses == ["pause"]
    assert len(runner.jobs) == 1  # the refresh after the action is queued


def test_resume_is_refreshed_through_the_status_read() -> None:
    status = FakeStatus()
    shell = ShellViewModel(status=status, indexer=_indexer())  # type: ignore[arg-type]  # duck-typed fake of StatusService
    shell.pause_ocr()

    shell.resume_ocr()

    assert status.pauses == ["pause", "resume"]
    assert shell.state.status.ocr.paused is False


def test_the_banner_source_reads_the_shell_report_and_never_the_index() -> None:
    status = FakeStatus()
    shell = ShellViewModel(status=status, indexer=_indexer())  # type: ignore[arg-type]  # duck-typed fake of StatusService
    cached = CachedStatus(shell)

    shell.refresh()
    first = cached.snapshot()
    second = cached.snapshot()

    assert status.reads == 1
    assert first is second is shell.state.status


@pytest.mark.parametrize("state", [DaemonState.RUNNING, DaemonState.IDLE, DaemonState.STOPPED])
def test_the_daemon_state_is_read_with_the_status(state: DaemonState) -> None:
    shell = ShellViewModel(status=FakeStatus(), indexer=_indexer(lambda: state))  # type: ignore[arg-type]  # duck-typed fake of StatusService

    assert shell.refresh().daemon is state
