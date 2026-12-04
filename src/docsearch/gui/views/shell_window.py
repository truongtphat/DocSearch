"""Main window of the desktop app (M5-T01). It only draws the view model's state.

Every visible text comes from the UI text catalog (M5-T02). The window redraws its texts when
the language changes.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QLabel, QMainWindow, QMenu, QWidget

from docsearch.domain.enums import FileState
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.services.daemon import DaemonState

REFRESH_MS = 1000
_DAEMON_KEYS: dict[DaemonState, str] = {
    DaemonState.RUNNING: "status.daemon.running",
    DaemonState.IDLE: "status.daemon.idle",
    DaemonState.STOPPED: "status.daemon.stopped",
}


def format_status_line(state: ShellState, catalog: Catalog) -> str:
    """One line of text for the status label, in the catalog's current language."""
    daemon = catalog.t(_DAEMON_KEYS[state.daemon])
    report = state.status
    if not report.indexed:
        return catalog.t("status.no_index", daemon=daemon)
    total = sum(report.files_by_state.values())
    complete = report.files_by_state.get(FileState.COMPLETE, 0)
    return catalog.t(
        "status.line",
        complete=complete,
        total=total,
        pages=report.ocr.remaining,
        daemon=daemon,
    )


class ShellWindow(QMainWindow):
    """Shows the status line, a language menu, and refreshes the status once per second."""

    def __init__(
        self, shell: ShellViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        # Keep strong references: Qt holds bound methods of plain objects weakly.
        self._shell = shell
        self._catalog = catalog
        self._label = QLabel(self)
        self.setCentralWidget(self._label)
        self._language_menu: QMenu = self.menuBar().addMenu(self._t("menu.language"))
        self._language_actions: dict[str, QAction] = {}
        self._build_language_menu()
        shell.subscribe(self.show_state)
        catalog.subscribe(self._on_language_changed)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._refresh)
        self._timer.start()
        self._apply_texts()
        self.show_state(shell.state)

    def _t(self, key: str, **params: object) -> str:
        return self._catalog.t(key, **params)

    def _build_language_menu(self) -> None:
        for code, name in self._catalog.available():
            action = QAction(name, self)
            action.setCheckable(True)
            action.triggered.connect(
                lambda _checked=False, code=code: self._catalog.set_language(code)
            )
            self._language_menu.addAction(action)
            self._language_actions[code] = action

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._t("app.title"))
        self._language_menu.setTitle(self._t("menu.language"))
        current = self._catalog.language
        for code, action in self._language_actions.items():
            action.setChecked(code == current)

    def _on_language_changed(self) -> None:
        self._apply_texts()
        self.show_state(self._shell.state)

    def _refresh(self) -> None:
        self._shell.refresh()

    def show_state(self, state: ShellState) -> None:
        """Redraw the status line for ``state``."""
        self._label.setText(format_status_line(state, self._catalog))

    def status_text(self) -> str:
        """The text currently shown in the status line."""
        return self._label.text()
