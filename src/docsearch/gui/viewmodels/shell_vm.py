"""View model of the main window: the status report and the indexer state (M5-T01, M5-T07).

The status is read by ``poll``, which runs through a ``Runner``: the app passes the thread-pool
runner, so the index query never runs on the UI thread. ``refresh`` reads at once and returns the
state (tests and the legacy shell window). Observers are told after every read. Pause, resume
and "Update now" go through the same runner. No PySide6 import here.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from docsearch.common.observable import Observable
from docsearch.domain.status import StatusReport
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService


@dataclass(frozen=True, slots=True)
class ShellState:
    """Everything the main window shows."""

    status: StatusReport
    daemon: DaemonState


class ShellViewModel:
    """Reads the status and the indexer state, and tells observers when they change."""

    def __init__(
        self,
        status: StatusService,
        indexer: IndexerProcess,
        runner: Runner = run_now,
    ) -> None:
        self._status = status
        self._indexer = indexer
        self._runner = runner
        self._polling = False
        self._changed: Observable[ShellState] = Observable()
        self._state = ShellState(status=StatusReport(indexed=False), daemon=DaemonState.STOPPED)

    @property
    def state(self) -> ShellState:
        """The state read by the last refresh or poll."""
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` with the new state after every refresh; returns an unsubscribe."""
        return self._changed.subscribe(callback)

    def refresh(self) -> ShellState:
        """Read the index and the daemon state now, on this thread, then notify observers."""
        self._apply(self._read())
        return self._state

    def poll(self) -> None:
        """Read the state through the runner; a poll already in flight is not doubled."""
        if self._polling:
            return
        self._polling = True
        self._runner(self._read, self._apply)

    def pause_ocr(self) -> None:
        """Ask the OCR workers to take no new page, then refresh."""
        self._act(self._status.pause_ocr)

    def resume_ocr(self) -> None:
        """Let the OCR workers claim pages again, then refresh."""
        self._act(self._status.resume_ocr)

    def update_now(self) -> None:
        """Start a pass now: starts the indexer when it is stopped, else wakes it."""
        self._act(self._indexer.update_now)

    def start_indexer(self) -> None:
        """Start the indexer process unless it already runs (at app start, on this thread)."""
        self._indexer.start()

    def stop_indexer(self) -> None:
        """Stop the indexer process (asks it to stop, then terminates it if it does not exit)."""
        self._indexer.stop()

    def _read(self) -> ShellState | None:
        """The status and daemon state. Called on the worker thread when polled."""
        return guarded(
            lambda: ShellState(
                status=self._status.snapshot(),
                daemon=self._indexer.daemon_state(),
            )
        )

    def _apply(self, state: ShellState | None) -> None:
        self._polling = False
        if state is not None:
            self._state = state
            self._changed.notify(state)

    def _act(self, action: Callable[[], object]) -> None:
        self._runner(lambda: guarded(action), self._after_action)

    def _after_action(self, _result: object) -> None:
        self.poll()


class CachedStatus:
    """The status source of the search view model: the report of the last shell read (M5-T07).

    The shell reads the index once per second; the search view model takes its banner figures
    from that same report instead of reading the index again.
    """

    def __init__(self, shell: ShellViewModel) -> None:
        self._shell = shell

    def snapshot(self) -> StatusReport:
        """The status report of the last shell read."""
        return self._shell.state.status
