"""The settings content (M5-T08, split in M14-T05, sections in M14-T16).

The panel is the whole settings page without a window frame: five sections as tabs, in this
order: Chung (general), Thư mục và lịch quét (folders), Bản quét (scans), Ứng dụng AI được kết nối
(agents, only when the window has an agents view model) and Dành cho bộ phận IT (it). The settings
dialog adds OK and Cancel around it; the Settings tab of the main window adds Save and Revert. Every
change goes to ``SettingsViewModel``; the panel never writes a file. Texts come from the UI catalog.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QLabel, QTabWidget, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.views.agents_page import AgentsPage
from docsearch.gui.views.settings_folders import FoldersSection
from docsearch.gui.views.settings_general import GeneralSection
from docsearch.gui.views.settings_it import ITSection, ItSources
from docsearch.gui.views.settings_scans import ScansSection
from docsearch.gui.views.settings_sections import SettingsSection, scrolled

GENERAL = "general"
FOLDERS = "folders"
SCANS = "scans"
AGENTS_TAB = "agents"  # the section name that opens the AI agents tab (M12-T06)
IT = "it"
SECTION_NAMES = (GENERAL, FOLDERS, SCANS, AGENTS_TAB, IT)
# Names the settings had before M14-T16; they still open the section that replaced them.
SECTION_ALIASES: dict[str, str] = {"advanced": IT}
TAB_TEXT_KEYS: dict[str, str] = {
    GENERAL: "settings.tab_general",
    FOLDERS: "settings.tab_folders",
    SCANS: "settings.tab_scans",
    AGENTS_TAB: "agents.tab",
    IT: "settings.tab_it",
}


def section_name(name: str | None) -> str | None:
    """The section a name opens (aliases resolved), or ``None`` for an unknown or missing name."""
    resolved = SECTION_ALIASES.get(name or "", name)
    return resolved if resolved in SECTION_NAMES else None


class SettingsPanel(QWidget):
    """The sections as tabs, and the message line under them."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        agents: AgentsViewModel | None = None,
        start_section: str | None = None,
        it_sources: ItSources | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._tabs = QTabWidget(self)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._tab_index: dict[str, int] = {}
        self._general = GeneralSection(vm, catalog, self, show=self._show)
        self._folders = FoldersSection(vm, catalog, self, show=self._show)
        self._scans = ScansSection(vm, catalog, self)
        self._it = ITSection(vm, catalog, self, show=self._show, sources=it_sources or ItSources())
        self._add_section(GENERAL, self._general)
        self._add_section(FOLDERS, self._folders)
        self._add_section(SCANS, self._scans)
        self._agents_page: AgentsPage | None = None
        if agents is not None:
            self._agents_page = AgentsPage(agents, catalog, parent=self)
            self._add_tab(AGENTS_TAB, self._agents_page)
        self._add_section(IT, self._it)
        layout = QVBoxLayout(self)
        layout.addWidget(self._tabs)
        layout.addWidget(self._message)
        self._unsubscribe: Callable[[], None] | None = catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._folders.reload_folders()
        self._folders.reload_excluded()
        if start_section is not None:
            self.select_section(start_section)

    def _add_section(self, name: str, section: SettingsSection) -> None:
        self._add_tab(name, scrolled(section, self))

    def _add_tab(self, name: str, page: QWidget) -> None:
        self._tabs.addTab(page, "")
        self._tab_index[name] = self._tabs.count() - 1

    # --- sections ------------------------------------------------------------------------
    def select_section(self, name: str) -> None:
        """Show the section ``name`` (see ``SECTION_NAMES``); no-op without agents for "agents"."""
        resolved = section_name(name)
        if resolved is None:
            raise ValueError(f"no settings section {name!r}")
        index = self._tab_index.get(resolved)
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
        """Stop listening to the catalog, the AI agents and the figures; safe to call twice."""
        if self._unsubscribe is None:
            return
        self._unsubscribe()
        self._unsubscribe = None
        self._it.dispose()
        if self._agents_page is not None:
            self._agents_page.dispose()

    # --- texts ---------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        for name, key in TAB_TEXT_KEYS.items():
            self._set_tab_text(name, key)
        for section in (self._general, self._folders, self._scans, self._it):
            section.apply_texts()
        for values in (self._general, self._folders, self._scans):
            values.reload_values()

    def _set_tab_text(self, name: str, key: str) -> None:
        index = self._tab_index.get(name)
        if index is not None:
            self._tabs.setTabText(index, self._catalog.t(key))

    def _show(self, key: str | None) -> None:
        self._message.setText("" if key is None else self._catalog.t(key))
