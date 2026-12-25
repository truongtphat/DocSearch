"""Main window of the desktop app (M5-T03, shell since M8-T04).

The window is a shell: the top bar (app name, the four named tabs, the language toggle) above a
stacked set of pages. Search is the default page (:class:`SearchPage`); the Settings page is the
Settings tab (M14-T05). The Activity tab is gone: its content is in the Overview (M14-T15). The
top bar orders the tabs by ``TAB_ORDER`` (``window_tabs``). The status bar at the bottom carries
the background line (``StatusBar``, M5-T07) and the file count. The menu bar and the toolbar are
gone; their items are in the top bar and on the search page. The window only switches pages and
draws its own status bar; the pages draw the view models' state and forward user actions.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import QMainWindow, QStackedWidget, QVBoxLayout, QWidget

from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneWiring
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.views.documents_page import DocumentsPage
from docsearch.gui.views.overview_page import OverviewPage
from docsearch.gui.views.search_page import SearchPage
from docsearch.gui.views.settings_it import ItSources
from docsearch.gui.views.settings_page import SettingsPage
from docsearch.gui.views.shell_window import REFRESH_MS, start_timer
from docsearch.gui.views.top_bar import TopBar
from docsearch.gui.views.window_footer import (
    build_footer,
    overview_opener,
    redraw_hotkey,
    redraw_searched,
)
from docsearch.gui.views.window_tabs import (
    TAB_INVOICES,
    TAB_OVERVIEW,
    TAB_SEARCH,
    TAB_SETTINGS,
    install_tab_shortcuts,
)

# The tab ids are re-exported here (M8-T04, M14-T05); the screenshot tools import them from here.
__all__ = [
    "TAB_INVOICES",
    "TAB_OVERVIEW",
    "TAB_SEARCH",
    "TAB_SETTINGS",
    "MainWindow",
]
# File counts and the "index incomplete" banner are read this often, off the UI thread.
SUMMARY_MS = 5000


class MainWindow(QMainWindow):
    """Top bar, the stacked pages and the status bar."""

    def __init__(
        self,
        search: SearchViewModel,
        shell: ShellViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        preview: PreviewViewModel | None = None,
        actions: ActionsViewModel | None = None,
        saved: SavedSearchesViewModel | None = None,
        activity: ActivityViewModel | None = None,
        problems: ProblemsViewModel | None = None,
        summary: SummaryViewModel | None = None,
        overview: OverviewViewModel | None = None,
        folders: FoldersViewModel | None = None,
        on_problems_opened: Callable[[], None] | None = None,
        on_help: Callable[[], None] | None = None,
        open_archives: Callable[[QWidget], None] | None = None,
        advanced_open: bool = False,
        remember_advanced_open: Callable[[bool], None] | None = None,
        folder_pane: FolderPaneWiring | None = None,
        agents: AgentsViewModel | None = None,
        invoices: InvoicesViewModel | None = None,
        contracts: ContractsViewModel | None = None,
        passage: PassageViewModel | None = None,
        invoice_passage: PassageViewModel | None = None,
        log: LogViewModel | None = None,
        on_save_logs: Callable[[], None] | None = None,
        settings_factory: Callable[[], SettingsViewModel] | None = None,
        hotkey_text: str = "",
        hide_window: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent)
        # Keep strong references to the view models and timers held by this window.
        self._search = search
        self._shell = shell
        self._agents = agents
        self._catalog = catalog
        self._hotkey_text = hotkey_text
        self._on_problems_opened = on_problems_opened
        self._open_archives = open_archives
        self._invoices_page: DocumentsPage | None = None
        self._overview_page: OverviewPage | None = None
        self._settings_page: SettingsPage | None = None
        self._pages: dict[str, QWidget] = {}
        self._current = TAB_SEARCH
        self._stack = QStackedWidget(self)
        self.top_bar = TopBar(catalog, self)
        self.top_bar.tab_chosen.connect(self.show_tab)
        if on_help is not None:
            self.top_bar.help_clicked.connect(on_help)
        self._shortcuts = install_tab_shortcuts(self, self.show_tab, lambda tab: tab in self._pages)
        self.search_page = SearchPage(
            search,
            catalog,
            self,
            preview=preview,
            actions=actions,
            saved=saved,
            summary=summary,
            advanced_open=advanced_open,
            remember_advanced_open=remember_advanced_open,
            folder_pane=folder_pane,
            hide_window=hide_window,
        )
        self._build_status_bar()
        self._build_central()
        self.add_page(TAB_SEARCH, "tab.search", self.search_page)
        if invoices is not None:
            # Read on the first show (M13-T11). The Contracts screen (M15-T23) is its switch.
            self._invoices_page = DocumentsPage(
                invoices,
                catalog,
                contracts=contracts,
                passage=passage,
                invoice_passage=invoice_passage,
                parent=self,
            )
            self.add_page(TAB_INVOICES, "tab.invoices", self._invoices_page)
        if overview is not None:
            self._overview_page = OverviewPage(
                overview,
                catalog,
                on_problems=self.open_activity,
                on_settings=self.open_settings,
                on_extract_archives=self._show_archives_dialog,
                shell=shell,
                folders=folders,
                summary=summary,
                activity=activity,
                problems=problems,
                log=log,
                on_save_logs=on_save_logs,
                parent=self,
            )
            self.add_page(TAB_OVERVIEW, "tab.overview", self._overview_page)
        if settings_factory is not None:
            it = ItSources(activity=activity, log=log, on_save_logs=on_save_logs)
            self._settings_page = SettingsPage(
                settings_factory, catalog, self, agents=agents, it_sources=it
            )
            self.add_page(TAB_SETTINGS, "tab.settings", self._settings_page)
        self._unsubscribers = [search.subscribe(self._redraw), self._activity_bar.dispose]
        if agents is not None:
            self._unsubscribers.append(agents.subscribe(self._redraw_badge))
        catalog.subscribe(self._apply_texts)
        self._shell_timer = start_timer(self, REFRESH_MS, self._on_shell_tick)
        self._summary_timer = start_timer(self, SUMMARY_MS, self._search.refresh_summary)
        self._apply_texts()
        self.show_tab(TAB_SEARCH)
        self._redraw()
        self._search.refresh_summary()
        if summary is not None:
            summary.load()

    # --- building --------------------------------------------------------------------------
    def _build_status_bar(self) -> None:
        footer = build_footer(
            self,
            self._shell,
            self._catalog,
            on_overview=overview_opener(self.show_tab, self._pages),
        )
        self._activity_bar = footer.activity_bar
        self._status_label = self._activity_bar.label  # tests and older code read it so
        self._hotkey_label = footer.hotkey
        self._searched_label = footer.searched
        self._about_label = footer.about

    def _build_central(self) -> None:
        central = QWidget(self)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.top_bar)
        layout.addWidget(self._stack, 1)
        self.setCentralWidget(central)

    # --- pages and tabs --------------------------------------------------------------------
    def add_page(self, tab_id: str, text_key: str, page: QWidget, *, first: bool = False) -> None:
        """Add a page under ``tab_id`` with its tab button; ``first`` puts it before the others."""
        if tab_id in self._pages:
            raise ValueError(f"the page {tab_id!r} is already in the window")
        self._pages[tab_id] = page
        if first:
            self._stack.insertWidget(0, page)
        else:
            self._stack.addWidget(page)
        self.top_bar.add_tab(tab_id, text_key, first=first)

    def show_tab(self, tab_id: str) -> None:
        """Show the page of ``tab_id`` and mark its tab button as the current one."""
        self._stack.setCurrentWidget(self._pages[tab_id])
        self._current = tab_id
        self.top_bar.set_current(tab_id)

    def current_tab(self) -> str:
        """The id of the tab shown."""
        return self._current

    def show_search(self) -> None:
        """The Search tab, with the cursor in the search box (tray, hotkey)."""
        self.show_tab(TAB_SEARCH)
        self.search_page.focus_search()

    def open_activity(self) -> None:
        """The Overview, scrolled to the "Cần xử lý" card; the problems hook runs (M14-T15)."""
        if self._overview_page is None:
            return
        self.show_tab(TAB_OVERVIEW)
        self._overview_page.show_problems()
        if self._on_problems_opened is not None:
            self._on_problems_opened()

    _open_activity = open_activity

    def open_settings(self, section: str | None = None) -> None:
        """The Settings tab, showing ``section`` (see ``SECTION_NAMES``) when given.

        Does nothing when the window was built without a settings factory.
        """
        if self._settings_page is None:
            return
        self._settings_page.show_section(section)
        self.show_tab(TAB_SETTINGS)

    def _show_archives_dialog(self) -> None:
        """The Overview's Extract archives button: the window that owns the dialog opens it."""
        if self._open_archives is not None:
            self._open_archives(self)

    def set_hotkey_text(self, text: str) -> None:
        """Show the shortcut in use in the footer; "" hides the hint (M14-T12)."""
        self._hotkey_text = text
        redraw_hotkey(self._hotkey_label, self._catalog, text)

    # --- texts -----------------------------------------------------------------------------
    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t("app.title"))
        redraw_hotkey(self._hotkey_label, self._catalog, self._hotkey_text)
        self._redraw_badge()

    def _on_shell_tick(self) -> None:
        """Every second: the shell's poll, and the AI agents read while the settings are shut."""
        self._shell.poll()
        if self._agents is not None:
            self._agents.tick(visible=False)

    def _redraw_badge(self) -> None:
        """The AI agents badge: the number of agent apps waiting for approval (M12-T06)."""
        if self._agents is None:
            return
        count = self._agents.state.pending_count
        self.top_bar.set_badge(count, self._catalog.t("agents.badge_tip", count=count))

    # --- drawing ---------------------------------------------------------------------------
    def _redraw(self) -> None:
        """The file count of the status bar follows the search view model."""
        redraw_searched(self._searched_label, self._catalog, self._search.corpus)

    # --- teardown --------------------------------------------------------------------------
    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt name
        """Stop listening to the view models; the window can then be dropped."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        if self._overview_page is not None:
            self._overview_page.dispose()
        if self._invoices_page is not None:
            self._invoices_page.dispose()
        if self._settings_page is not None:
            self._settings_page.dispose()
        self.search_page.dispose()
        super().closeEvent(event)
