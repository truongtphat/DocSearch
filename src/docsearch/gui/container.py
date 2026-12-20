"""Composition root of the desktop app: the CLI container plus the GUI pieces (M5-T01).

The GUI reads the index with the same services as the CLI. It never creates the index just by
looking at it: when no index file exists, the daemon is reported as stopped.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import ConfigError
from docsearch.common.paths import LOGS_DIR_NAME, app_data_dir
from docsearch.config.settings import Settings
from docsearch.gui.actions import ActionsViewModel, QtClipboard
from docsearch.gui.config_io import (
    advanced_panel_saver,
    config_loader,
    config_saver,
    group_preference_saver,
)
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.index_access import (
    _clear_stop,
    _current_daemon_state,
    _request_stop,
    _request_wake,
)
from docsearch.gui.indexer_process import IndexerProcess, launch_daemon
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.archives_vm import ArchivesViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.log_bundle_vm import LogBundleViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import RecentRecorder, SearchViewModel, StatusSource
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import CachedStatus, ShellViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.viewmodels.tray_vm import TrayViewModel
from docsearch.gui.workers import PoolRunner
from docsearch.platform.notify import Notifier
from docsearch.platform.opener import default_opener
from docsearch.platform.scheduler import TaskScheduler
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.agent_setup import running_launch_command
from docsearch.services.alerts import AlertService
from docsearch.services.container import Container, build_container
from docsearch.services.export import ExportService
from docsearch.services.maintenance import MaintenanceService
from docsearch.services.metrics import build_resource_monitor
from docsearch.services.saved_searches import SavedSearchBackend, SavedSearchService
from docsearch.services.search import SearchService
from docsearch.services.status import default_index_exists
from docsearch.services.summary import MorningSummaryService

# The config savers and loaders are re-exported: the tests and the screenshot tools import them
# from this module.
__all__ = [
    "advanced_panel_saver",
    "config_loader",
    "config_saver",
    "group_preference_saver",
]


@dataclass(frozen=True, slots=True)
class GuiContainer:
    """The CLI container and the objects only the desktop app needs."""

    container: Container
    indexer: IndexerProcess
    shell: ShellViewModel
    search: SearchViewModel
    catalog: Catalog
    preview: PreviewViewModel
    actions: ActionsViewModel
    saved: SavedSearchesViewModel
    activity: ActivityViewModel
    problems: ProblemsViewModel
    summary: SummaryViewModel
    overview: OverviewViewModel
    agents: AgentsViewModel
    invoices: InvoicesViewModel
    log: LogViewModel
    log_bundle: LogBundleViewModel
    alerts: AlertService
    maintenance: MaintenanceService
    save: Callable[[Settings], None]
    load: Callable[[], Settings]
    # The search tab's Advanced panel: open at start, and the saver of a change (M11-T14).
    advanced_open: bool = False
    remember_advanced_open: Callable[[bool], None] | None = None


def build_indexer() -> IndexerProcess:
    """The indexer process controller. Creating it starts nothing."""
    return IndexerProcess(
        launcher=launch_daemon,
        state=_current_daemon_state,
        stop=_request_stop,
        reset=_clear_stop,
        wake=_request_wake,
    )


def build_gui_container(
    settings: Settings,
    *,
    config_file: Path | None = None,
    indexer: IndexerProcess | None = None,
) -> GuiContainer:
    """Build the services, the view models and the UI text catalog. Reads no user files.

    ``indexer`` lets the first-run wizard hand over the process it started (M5-T08).
    """
    container = build_container(settings)
    indexer = build_indexer() if indexer is None else indexer
    shell = ShellViewModel(status=container.status, indexer=indexer, runner=PoolRunner())
    catalog = load_catalog()
    saved_service = SavedSearchService()
    # The banner reads the shell's one report per second, not the index again (M5-T07).
    search = build_search_view_model(
        container.search,
        CachedStatus(shell),
        catalog,
        recent=saved_service,
        grouped=settings.group_by_file,
        remember_grouped=group_preference_saver(config_file),
    )
    preview = PreviewViewModel(service=container.preview, runner=PoolRunner())
    actions = build_actions_view_model(container, search)
    saved = build_saved_searches_view_model(saved_service, search)
    activity = ActivityViewModel(
        status=container.status,
        runner=PoolRunner(),
        resources=build_resource_monitor().read,
    )
    problems = ProblemsViewModel(service=container.status, runner=PoolRunner())
    summary = SummaryViewModel(MorningSummaryService(), runner=PoolRunner())
    overview = OverviewViewModel(shell)
    agents = build_agents_view_model(config_file)
    invoices = build_invoices_view_model(container, catalog)
    log = LogViewModel(
        container.logs,
        catalog,
        runner=PoolRunner(),
        opener=container.opening,
        folder=app_data_dir() / LOGS_DIR_NAME,
    )
    log_bundle = LogBundleViewModel(container.log_bundle, catalog, runner=PoolRunner())
    return GuiContainer(
        container=container,
        indexer=indexer,
        shell=shell,
        search=search,
        catalog=catalog,
        preview=preview,
        actions=actions,
        saved=saved,
        activity=activity,
        problems=problems,
        summary=summary,
        overview=overview,
        agents=agents,
        invoices=invoices,
        log=log,
        log_bundle=log_bundle,
        alerts=AlertService(),
        maintenance=MaintenanceService(container.status),
        save=config_saver(config_file),
        load=config_loader(config_file),
        advanced_open=settings.advanced_open,
        remember_advanced_open=advanced_panel_saver(config_file),
    )


def build_invoices_view_model(container: Container, catalog: Catalog) -> InvoicesViewModel:
    """The Invoices tab's view model (M13-T11): the invoice service, and the opener of the files.

    It reads the index only when the tab is first shown (the view calls ``refresh``).
    """
    return InvoicesViewModel(
        source=container.invoices,
        opener=container.opening,
        catalog=catalog,
        runner=PoolRunner(),
    )


def build_agents_view_model(config_file: Path | None) -> AgentsViewModel:
    """The AI agents section (M12-T05): the agent access service on the config file given."""
    return AgentsViewModel(
        AgentAccessService(
            load=config_loader(config_file),
            save=config_saver(config_file),
        ),
        runner=PoolRunner(),
        launch=lambda: running_launch_command(
            config_file.absolute() if config_file is not None else None
        ),
    )


def build_settings_view_model(gui: GuiContainer) -> SettingsViewModel:
    """The settings window's view model, from the config file as it is now (M5-T08)."""
    return SettingsViewModel(
        base=gui.load(),
        save=gui.save,
        indexer=gui.indexer,
        maintenance=gui.maintenance,
        catalog=gui.catalog,
        runner=PoolRunner(),
        schedule=TaskScheduler(),
    )


def build_archives_view_model(gui: GuiContainer) -> ArchivesViewModel:
    """The Extract archives dialog's view model (M9-T10): the same archive service as the CLI.

    The folders are read from the config file when the dialog plans, so the dialog always uses
    the folders saved now. Updating the index after extraction goes through the shell.
    """
    load = gui.load
    return ArchivesViewModel(
        service=gui.container.archives,
        runner=PoolRunner(),
        roots=lambda: load().roots,
        update_now=gui.shell.update_now,
    )


def build_tray_view_model(gui: GuiContainer, notifier: Notifier) -> TrayViewModel:
    """The tray's view model: the shell state, the alert state and the notifications setting.

    The setting is read from the config file when a notification is about to be shown, so a
    change in the settings window applies at once. A config that cannot be read means "off".
    """
    return TrayViewModel(
        shell=gui.shell,
        alerts=gui.alerts,
        notifier=notifier,
        notifications=lambda: _notifications_wanted(gui.load),
        catalog=gui.catalog,
        runner=PoolRunner(),
    )


def _notifications_wanted(load: Callable[[], Settings]) -> bool:
    try:
        return load().notifications
    except ConfigError:
        return False


def build_saved_searches_view_model(
    service: SavedSearchBackend, search: SearchViewModel
) -> SavedSearchesViewModel:
    """The saved and recent searches panel's view model (M5-T06); no index means empty lists."""
    return SavedSearchesViewModel(
        service=service,
        search=search,
        index_exists=default_index_exists,
        runner=PoolRunner(),
    )


def build_actions_view_model(container: Container, search: SearchViewModel) -> ActionsViewModel:
    """The result actions: opening, printing and copies through the platform and services."""
    return ActionsViewModel(
        opening=container.opening,
        shell=default_opener(),
        copies=container.copies,
        export=ExportService(container.search),
        clipboard=QtClipboard(),
        runner=PoolRunner(),
        search=search,
    )


def build_search_view_model(
    service: SearchService,
    status: StatusSource,
    catalog: Catalog,
    *,
    recent: RecentRecorder | None = None,
    grouped: bool = False,
    remember_grouped: Callable[[bool], None] | None = None,
) -> SearchViewModel:
    """The search window's view model: searches run on the thread pool, never the UI thread.

    ``recent`` stores each finished search as a recent one (M5-T06). ``grouped`` is the saved
    "Group by file" choice; ``remember_grouped`` stores a change of it (M8-T12). The chips count
    the files per type (M14-T08).
    """
    return SearchViewModel(
        service=service,
        status=status,
        index_exists=default_index_exists,
        catalog=catalog,
        runner=PoolRunner(),
        recent=recent,
        grouped=grouped,
        remember_grouped=remember_grouped,
        counts_enabled=True,
    )
