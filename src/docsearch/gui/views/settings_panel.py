"""The settings content (M5-T08, split in M14-T05): General, Advanced and AI agents sections.

The panel is the whole settings page without a window frame. The settings dialog adds OK and
Cancel around it; the Settings tab of the main window adds Save and Revert. Every change goes to
``SettingsViewModel``; the panel never writes a file. Texts come from the UI text catalog.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.agents_page import AgentsPage
from docsearch.gui.views.settings_advanced import AdvancedSection
from docsearch.gui.views.settings_general import GeneralSection
from docsearch.gui.views.settings_sections import scrolled

GENERAL = "general"
ADVANCED = "advanced"
AGENTS_TAB = "agents"  # the section name that opens the AI agents tab (M12-T06)
SECTION_NAMES = (GENERAL, ADVANCED, AGENTS_TAB)


class SettingsPanel(QWidget):
    """The three sections as tabs, and the message line under them."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        agents: AgentsViewModel | None = None,
        start_section: str | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._tabs = QTabWidget(self)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._tab_index: dict[str, int] = {}
        self._general = GeneralSection(vm, catalog, self, show=self._show)
        self._advanced = AdvancedSection(vm, catalog, self, show=self._show)
        self._add_tab(GENERAL, scrolled(self._general, self))
        self._add_tab(ADVANCED, scrolled(self._advanced, self))
        self._agents_page: AgentsPage | None = None
        if agents is not None:
            self._agents_page = AgentsPage(agents, catalog, parent=self)
            self._add_tab(AGENTS_TAB, self._agents_page)
        layout = QVBoxLayout(self)
        layout.addWidget(self._tabs)
        layout.addWidget(self._message)
        self._unsubscribe: Callable[[], None] | None = catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._general.reload_folders()
        self._advanced.reload_excluded()
        if start_section is not None:
            self.select_section(start_section)

    def _add_tab(self, name: str, page: QWidget) -> None:
        self._tabs.addTab(page, "")
        self._tab_index[name] = self._tabs.count() - 1

    # --- sections ------------------------------------------------------------------------
    def select_section(self, name: str) -> None:
        """Show the section ``name`` ("general", "advanced" or "agents"); no-op without agents."""
        if name not in SECTION_NAMES:
            raise ValueError(f"no settings section {name!r}")
        index = self._tab_index.get(name)
        if index is not None:
            self._tabs.setCurrentIndex(index)

    def current_section(self) -> str:
        """The name of the section shown."""
        current = self._tabs.currentIndex()
        for name, index in self._tab_index.items():
            if index == current:
                return name
        return GENERAL

    # --- actions -------------------------------------------------------------------------
    def apply(self) -> bool:
        """Forward the changes to the view model; True when they were saved."""
        outcome = self._vm.apply()
        self._show(outcome.error)
        return outcome.error is None

    def dispose(self) -> None:
        """Stop listening to the catalog and the AI agents; safe to call twice."""
        if self._unsubscribe is None:
            return
        self._unsubscribe()
        self._unsubscribe = None
        if self._agents_page is not None:
            self._agents_page.dispose()

    # --- texts ---------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        self._set_tab_text(GENERAL, "settings.tab_general")
        self._set_tab_text(ADVANCED, "settings.tab_advanced")
        self._set_tab_text(AGENTS_TAB, "agents.tab")
        self._general.apply_texts()
        self._advanced.apply_texts()
        self._general.reload_values()
        self._advanced.reload_values()

    def _set_tab_text(self, name: str, key: str) -> None:
        index = self._tab_index.get(name)
        if index is not None:
            self._tabs.setTabText(index, self._catalog.t(key))

    def _show(self, key: str | None) -> None:
        self._message.setText("" if key is None else self._catalog.t(key))
