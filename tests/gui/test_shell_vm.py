"""The main window's view model: refresh, observers and indexer control (M5-T01).

The view model must not import PySide6, so these tests run without a Qt event loop.
"""

from __future__ import annotations

import ast
from collections.abc import Callable
from pathlib import Path

from docsearch.domain.enums import FileState
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels import shell_vm
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.services.daemon import DaemonState


class FakeStatus:
    """Returns the reports in order; the last one repeats."""

    def __init__(self, *reports: StatusReport) -> None:
        self._reports = list(reports)
        self.calls = 0

    def snapshot(self) -> StatusReport:
        self.calls += 1
        if len(self._reports) > 1:
            return self._reports.pop(0)
        return self._reports[0]


class FakeHandle:
    """A process that exits only when terminated."""

    def __init__(self) -> None:
        self.terminated = False

    def poll(self) -> int | None:
        return 1 if self.terminated else None

    def terminate(self) -> None:
        self.terminated = True


def _indexer(
    state: Callable[[], DaemonState] = lambda: DaemonState.STOPPED,
    launched: list[FakeHandle] | None = None,
    stopped: list[bool] | None = None,
) -> IndexerProcess:
    handles: list[FakeHandle] = [] if launched is None else launched
    stops: list[bool] = [] if stopped is None else stopped

    def launch(args: object) -> FakeHandle:
        handle = FakeHandle()
        handles.append(handle)
        return handle

    return IndexerProcess(
        launcher=launch,
        state=state,
        stop=lambda: stops.append(True),
        sleep=lambda _seconds: None,
        clock=_ticking_clock(),
    )


def _ticking_clock() -> Callable[[], float]:
    now = [0.0]

    def clock() -> float:
        now[0] += 1.0
        return now[0]

    return clock


def _report(complete: int) -> StatusReport:
    return StatusReport(
        indexed=True,
        files_by_state={FileState.COMPLETE: complete},
        ocr=OcrProgress(total=4, done=1),
    )


def test_refresh_reads_status_and_daemon_state() -> None:
    status = FakeStatus(_report(complete=2))
    shell = ShellViewModel(
        status=status,  # type: ignore[arg-type]  # duck-typed fake of StatusService
        indexer=_indexer(state=lambda: DaemonState.RUNNING),
    )

    state = shell.refresh()

    assert state.status.files_by_state[FileState.COMPLETE] == 2
    assert state.daemon is DaemonState.RUNNING
    assert shell.state is state
    assert status.calls == 1


def test_refresh_notifies_every_observer_with_the_new_state() -> None:
    shell = ShellViewModel(
        status=FakeStatus(_report(complete=1), _report(complete=3)),  # type: ignore[arg-type]
        indexer=_indexer(),
    )
    seen: list[ShellState] = []
    shell.subscribe(seen.append)

    shell.refresh()
    shell.refresh()

    assert [s.status.files_by_state[FileState.COMPLETE] for s in seen] == [1, 3]


def test_unsubscribed_observer_is_not_called() -> None:
    shell = ShellViewModel(
        status=FakeStatus(_report(complete=1)),  # type: ignore[arg-type]
        indexer=_indexer(),
    )
    seen: list[ShellState] = []
    unsubscribe = shell.subscribe(seen.append)
    unsubscribe()

    shell.refresh()

    assert seen == []


def test_start_and_stop_indexer_delegate_to_the_process() -> None:
    launched: list[FakeHandle] = []
    stopped: list[bool] = []
    shell = ShellViewModel(
        status=FakeStatus(_report(complete=0)),  # type: ignore[arg-type]
        indexer=_indexer(launched=launched, stopped=stopped),
    )

    shell.start_indexer()
    shell.stop_indexer()

    assert len(launched) == 1
    assert stopped == [True]


def test_view_model_module_does_not_import_pyside6() -> None:
    tree = ast.parse(Path(shell_vm.__file__).read_text(encoding="utf-8"))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module is not None:
            imported.add(node.module)

    assert not {name for name in imported if name.split(".")[0] == "PySide6"}
    assert "docsearch.common.observable" in imported
