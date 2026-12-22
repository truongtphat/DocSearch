"""The Settings tab of the main window (M14-T05): the settings panel with Save and Revert.

The panel is built again every time the tab is shown, from the config file as it is now, exactly
as opening the settings dialog did. Save applies the changes; Revert builds the panel again and so
drops them. All sections are saved together (M14-T16).
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import SETTINGS_REVERT, SETTINGS_SAVE, named
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.settings_it import ItSources
from docsearch.gui.views.settings_panel import SettingsPanel
from docsearch.gui.widgets.buttons import ActionButton, Variant

PANEL_INDEX = 1  # the panel sits between the title and the footer


class SettingsPage(QWidget):
    """The title, the settings panel and the Save / Revert footer."""

    def __init__(
        self,
        factory: Callable[[], SettingsViewModel],
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        agents: AgentsViewModel | None = None,
        it_sources: ItSources | None = None,
    ) -> None:
        super().__init__(parent)
        self._factory = factory
        self._catalog = catalog
        self._agents = agents
        self._it_sources = it_sources or ItSources()
        self._panel: SettingsPanel | None = None
        self._fresh = False
        self._title = QLabel(self)
        self._title.setProperty("role", "title")
        self._save = named(ActionButton("", Variant.PRIMARY, parent=self), SETTINGS_SAVE)
        self._revert = named(ActionButton("", Variant.SECONDARY, parent=self), SETTINGS_REVERT)
        self._save.clicked.connect(self._on_save)
        self._revert.clicked.connect(self._on_revert)
        self._column = QVBoxLayout(self)
        self._build_layout()
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()

    def _build_layout(self) -> None:
        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(self._revert)
        footer.addWidget(self._save)
        self._column.addWidget(self._title)
        self._column.addLayout(footer)

    # --- showing -------------------------------------------------------------------------
    def show_section(self, section: str | None = None) -> None:
        """Build the panel now, showing ``section`` (see ``SECTION_NAMES``) in it.

        The window calls this before it shows the tab, so the tab does not build it again.
        """
        self._mount(section)
        self._fresh = True

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        if not self._fresh:
            self._mount(None)
        self._fresh = False
        super().showEvent(event)

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        self._fresh = False
        super().hideEvent(event)

    def _mount(self, section: str | None) -> None:
        """Replace the panel with one built from the config as it is now."""
        old = self._panel
        panel = SettingsPanel(
            self._factory(),
            self._catalog,
            self,
            agents=self._agents,
            start_section=section,
            it_sources=self._it_sources,
        )
        self._place(old, panel)
        self._panel = panel

    def _place(self, old: SettingsPanel | None, panel: SettingsPanel) -> None:
        if old is None:
            self._column.insertWidget(PANEL_INDEX, panel)
            return
        self._column.replaceWidget(old, panel)
        old.dispose()
        old.hide()
        old.setParent(None)
        old.deleteLater()

    # --- actions -------------------------------------------------------------------------
    def _on_save(self) -> None:
        if self._panel is not None:
            self._panel.apply()

    def _on_revert(self) -> None:
        section = self._panel.current_section() if self._panel is not None else None
        self._mount(section)

    def dispose(self) -> None:
        """Stop listening to the catalog and the panel's sources; the window is closing."""
        if self._panel is not None:
            self._panel.dispose()
        self._unsubscribe()

    # --- texts ---------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        self._title.setText(self._catalog.t("settings.page_title"))
        self._save.setText(self._catalog.t("settings.save"))
        self._revert.setText(self._catalog.t("settings.revert"))
