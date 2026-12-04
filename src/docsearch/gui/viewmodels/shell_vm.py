"""View model of the main window: the status report and the indexer state (M5-T01).

No PySide6 import here: views subscribe to the ``Observable`` and redraw. Tests call
``refresh`` directly and need no Qt event loop.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from docsearch.common.observable import Observable
from docsearch.domain.status import StatusReport
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService


@dataclass(frozen=True, slots=True)
class ShellState:
    """Everything the main window shows."""

    status: StatusReport
    daemon: DaemonState


class ShellViewModel:
    """Reads the status and the indexer state, and tells observers when they change."""

    def __init__(self, status: StatusService, indexer: IndexerProcess) -> None:
        self._status = status
        self._indexer = indexer
        self._changed: Observable[ShellState] = Observable()
        self._state = ShellState(status=StatusReport(indexed=False), daemon=DaemonState.STOPPED)

    @property
    def state(self) -> ShellState:
        """The state read by the last :meth:`refresh`."""
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` with the new state after every refresh; returns an unsubscribe."""
        return self._changed.subscribe(callback)

    def refresh(self) -> ShellState:
        """Read the index and the daemon state, then notify observers."""
        self._state = ShellState(
            status=self._status.snapshot(),
            daemon=self._indexer.daemon_state(),
        )
        self._changed.notify(self._state)
        return self._state

    def start_indexer(self) -> None:
        """Start the indexer process unless it already runs."""
        self._indexer.start()

    def stop_indexer(self) -> None:
        """Stop the indexer process (asks it to stop, then terminates it if it does not exit)."""
        self._indexer.stop()
