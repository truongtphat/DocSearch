"""Composition root of the desktop app: the CLI container plus the GUI pieces (M5-T01).

The GUI reads the index with the same services as the CLI. It never creates the index just by
looking at it: when no index file exists, the daemon is reported as stopped.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path

from docsearch.common.errors import ConfigError
from docsearch.common.paths import LOGS_DIR_NAME, app_data_dir
from docsearch.config.settings import Settings
from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.config_io import (
    advanced_panel_saver,
    config_loader,
    config_saver,
)
from docsearch.gui.folder_pane_build import build_folder_pane
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.index_access import (
    _clear_stop,
    _current_daemon_state,
    _request_stop,
    _request_wake,
)
from docsearch.gui.indexer_process import IndexerProcess, launch_daemon
from docsearch.gui.view_model_builders import (
    build_actions_view_model,
    build_agents_view_model,
    build_contracts_view_model,
    build_invoices_view_model,
    build_passage_view_model,
    build_saved_searches_view_model,
    build_search_view_model,
)
from docsearch.gui.viewmodels.activity_vm import ActivityViewModel
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.archives_vm import ArchivesViewModel
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneWiring
from docsearch.gui.viewmodels.folders_vm import FoldersViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.log_bundle_vm import LogBundleViewModel
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.overview_vm import OverviewViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.problems_vm import CARD_PAGE_SIZE, ProblemsViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.settings_vm import SettingsViewModel
from docsearch.gui.viewmodels.shell_vm import CachedStatus, ShellViewModel
from docsearch.gui.viewmodels.summary_vm import SummaryViewModel
from docsearch.gui.viewmodels.tray_vm import TrayViewModel
from docsearch.gui.workers import PoolRunner
from docsearch.platform.notify import Notifier
from docsearch.platform.scheduler import TaskScheduler
from docsearch.services.alerts import AlertService
from docsearch.services.container import Container, build_container
from docsearch.services.maintenance import MaintenanceService
from docsearch.services.metrics import build_resource_monitor
from docsearch.services.saved_searches import SavedSearchService
from docsearch.services.summary import MorningSummaryService

# The config savers and loaders are re-exported: the tests and the screenshot tools import them
# from this module.
__all__ = [
    "advanced_panel_saver",
    "config_loader",
    "config_saver",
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
    # The Contracts screen (M15-T11): its view model, built without reading the index.
    contracts: ContractsViewModel
    # The page beside a chosen contract (M15-T26): its view model, built without reading the index.
    passage: PassageViewModel
    # The page beside a PDF or scan invoice (M15-T36): its own view model, built the same way.
    invoice_passage: PassageViewModel
    log: LogViewModel
    log_bundle: LogBundleViewModel
    alerts: AlertService
    maintenance: MaintenanceService
    save: Callable[[Settings], None]
    load: Callable[[], Settings]
    # The search tab's Advanced panel: open at start, and the saver of a change (M11-T14).
    advanced_open: bool = False
    remember_advanced_open: Callable[[bool], None] | None = None
    # The search tab's folder pane: its view model and the savers of its state (M14-T09).
    folder_pane: FolderPaneWiring | None = None
    # The Overview's watched-folder rows and actions (M14-T14); set after the rest is built.
    folders: FoldersViewModel | None = None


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
    catalog = load_catalog(settings.ui_language)
    saved_service = SavedSearchService()
    # The banner reads the shell's one report per second, not the index again (M5-T07).
    search = build_search_view_model(
        container.search,
        CachedStatus(shell),
        catalog,
        recent=saved_service,
        # Always grouped by file (M14-T25): the saved "group_by_file" value is not read.
        grouped=True,
    )
    preview = PreviewViewModel(service=container.preview, runner=PoolRunner())
    actions = build_actions_view_model(container, search)
    saved = build_saved_searches_view_model(saved_service, search)
    activity = ActivityViewModel(
        status=container.status,
        runner=PoolRunner(),
        resources=build_resource_monitor().read,
    )
    problems = ProblemsViewModel(
        service=container.status,
        runner=PoolRunner(),
        page_size=CARD_PAGE_SIZE,
        files=container.opening,
    )
    summary = SummaryViewModel(MorningSummaryService(), runner=PoolRunner())
    overview = OverviewViewModel(shell)
    agents = build_agents_view_model(config_file)
    invoices = build_invoices_view_model(container, catalog)
    contracts = build_contracts_view_model(container, catalog)
    passage = build_passage_view_model(container)
    invoice_passage = build_passage_view_model(container)
    log = LogViewModel(
        container.logs,
        catalog,
        runner=PoolRunner(),
        opener=container.opening,
        folder=app_data_dir() / LOGS_DIR_NAME,
    )
    log_bundle = LogBundleViewModel(container.log_bundle, catalog, runner=PoolRunner())
    gui = GuiContainer(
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
        contracts=contracts,
        passage=passage,
        invoice_passage=invoice_passage,
        log=log,
        log_bundle=log_bundle,
        alerts=AlertService(),
        maintenance=MaintenanceService(container.status),
        save=config_saver(config_file),
        load=config_loader(config_file),
        advanced_open=settings.advanced_open,
        remember_advanced_open=advanced_panel_saver(config_file),
        folder_pane=build_folder_pane(search, settings, config_file),
    )
    return replace(gui, folders=build_folders_view_model(gui))


def build_folders_view_model(gui: GuiContainer) -> FoldersViewModel:
    """The Overview's folder rows and actions (M14-T14), over the same services as the CLI.

    Add and Remove use a fresh Settings view model on the config as it is now, so they go through
    the same save and indexer restart as the Settings tab. They share one runner that lives as long
    as the app: the restart must outlive the view model that asked for it.
    """
    runner = PoolRunner()
    return FoldersViewModel(
        reader=gui.container.status,
        opener=gui.container.opening,
        scan=gui.shell,
        settings=lambda: build_settings_view_model(gui, runner=runner),
        load=gui.load,
        shell=gui.shell,
        runner=runner,
        after_removal=lambda: _reread_folder_pane(gui),
    )


def _reread_folder_pane(gui: GuiContainer) -> None:
    """After a folder removal the Search tab's folder pane reads its folders again (M14-T24)."""
    if gui.folder_pane is not None:
        gui.folder_pane.view_model.refresh()


def build_settings_view_model(
    gui: GuiContainer,
    on_hotkey_changed: Callable[[str], None] | None = None,
    *,
    runner: PoolRunner | None = None,
    on_theme_changed: Callable[[str], None] | None = None,
) -> SettingsViewModel:
    """The settings window's view model, from the config file as it is now (M5-T08).

    ``on_hotkey_changed`` receives the new shortcut text after a save that changed it (M14-T12).
    ``runner`` is for a caller that drops the view model at once (M14-T14). ``on_theme_changed``
    receives the new ``theme`` setting after a save that changed it (M14-T16).
    """
    return SettingsViewModel(
        base=gui.load(),
        save=gui.save,
        indexer=gui.indexer,
        maintenance=gui.maintenance,
        catalog=gui.catalog,
        runner=PoolRunner() if runner is None else runner,
        schedule=TaskScheduler(),
        on_hotkey_changed=on_hotkey_changed,
        on_theme_changed=on_theme_changed,
        removal=gui.container.folder_removal,
        load=gui.load,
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
