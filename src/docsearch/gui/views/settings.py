"""The settings dialog (M5-T08): the settings panel with OK and Cancel.

The content (five sections, M14-T16) lives in :class:`SettingsPanel`: ``settings_panel`` with one
module per section (``settings_general``, ``settings_folders``, ``settings_scans``, ``settings_it``)
and ``settings_sections`` for the shared frame. This window only adds the OK/Cancel frame: OK
applies the changes, Cancel drops them. The names the tests import from here stay importable from
this module.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings_folders import NIGHTLY_TIME_LENGTH
from docsearch.gui.views.settings_panel import AGENTS_TAB, SettingsPanel, section_name
from docsearch.gui.views.settings_scans import DPI_MAX, DPI_MIN, OCR_LABEL_KEYS

__all__ = [
    "AGENTS_TAB",
    "DPI_MAX",
    "DPI_MIN",
    "NIGHTLY_TIME_LENGTH",
    "OCR_LABEL_KEYS",
    "SettingsDialog",
]


class SettingsDialog(QDialog):
    """The settings window; OK applies the changes, Cancel drops them."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        agents: AgentsViewModel | None = None,
        start_tab: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self.setMinimumSize(TOKENS.dialog_min_width, TOKENS.dialog_min_height)
        start_section = section_name(start_tab)
        self._panel = SettingsPanel(vm, catalog, self, agents=agents, start_section=start_section)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        ok_button = self._buttons.button(QDialogButtonBox.StandardButton.Ok)
        if ok_button is not None:
            ok_button.setProperty("primary", True)
        self._buttons.accepted.connect(self._on_ok)
        self._buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self._panel)
        layout.addWidget(self._buttons)
        self._unsubscribe = catalog.subscribe(self._apply_title)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self._apply_title()

    def done(self, result: int) -> None:
        """Close the window: stop listening to the catalog, then let Qt finish closing."""
        self._unsubscribe()
        self._panel.dispose()
        super().done(result)

    def _apply_title(self) -> None:
        self.setWindowTitle(self._catalog.t("settings.title"))

    def _on_ok(self) -> None:
        if self._panel.apply():
            self.accept()
