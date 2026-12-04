"""Main window of the desktop app (M5-T01). It only draws the view model's state.

The text is hard-coded here for now; M5-T02 moves it to the message catalog.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QMainWindow, QWidget

from docsearch.domain.enums import FileState
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.services.daemon import DaemonState

REFRESH_MS = 1000
TITLE = "DocSearch"
_DAEMON_TEXT: dict[DaemonState, str] = {
    DaemonState.RUNNING: "running",
    DaemonState.IDLE: "idle",
    DaemonState.STOPPED: "stopped",
}


def format_status_line(state: ShellState) -> str:
    """One line of text for the status label."""
    daemon = _DAEMON_TEXT[state.daemon]
    report = state.status
    if not report.indexed:
        return f"No index yet | Indexer: {daemon}"
    total = sum(report.files_by_state.values())
    complete = report.files_by_state.get(FileState.COMPLETE, 0)
    return (
        f"Files complete: {complete} of {total} | "
        f"OCR pages left: {report.ocr.remaining} | Indexer: {daemon}"
    )


class ShellWindow(QMainWindow):
    """Shows the status line and refreshes it from the view model once per second."""

    def __init__(self, shell: ShellViewModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(TITLE)
        # Keep a strong reference: Qt holds bound methods of plain objects weakly.
        self._shell = shell
        self._label = QLabel(self)
        self.setCentralWidget(self._label)
        shell.subscribe(self.show_state)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self.show_state(shell.state)

    def _refresh(self) -> None:
        self._shell.refresh()

    def show_state(self, state: ShellState) -> None:
        """Redraw the status line for ``state``."""
        self._label.setText(format_status_line(state))

    def status_text(self) -> str:
        """The text currently shown in the status line."""
        return self._label.text()
