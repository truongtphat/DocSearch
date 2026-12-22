"""The log in its own window (M14-T15): the log view of M13-T22, opened from the History card.

The window is non-modal. It is built once by the History card, which reuses it while it exists.
The log view reads only while this window is shown (its own timer and show events). The window
has the same texts as the log view; the owner calls :meth:`dispose` when the main window closes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import LOG_WINDOW
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.views.log_view import LogView

WINDOW_SIZE: Final = (960, 600)


class LogWindow(QWidget):
    """A top-level window with the log view and the title "Log" (in the catalog's language)."""

    def __init__(
        self,
        vm: LogViewModel,
        catalog: Catalog,
        on_save_logs: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Window)
        self.setObjectName(LOG_WINDOW)
        self._catalog = catalog
        self._view = LogView(vm, catalog, on_save_logs, self)
        layout = QVBoxLayout(self)
        layout.addWidget(self._view)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self.resize(*WINDOW_SIZE)

    def log_view(self) -> LogView:
        """The log view inside the window."""
        return self._view

    def dispose(self) -> None:
        """Stop listening to the catalog and to the log; the main window is closing."""
        self._unsubscribe()
        self._view.dispose()

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t("log.title"))
