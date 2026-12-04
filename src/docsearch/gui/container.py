"""Composition root of the desktop app: the CLI container plus the GUI pieces (M5-T01).

The GUI reads the index with the same services as the CLI. It never creates the index just by
looking at it: when no index file exists, the daemon is reported as stopped.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from docsearch.config.settings import Settings
from docsearch.gui.actions import ActionsViewModel, QtClipboard
from docsearch.gui.i18n import Catalog, load_catalog
from docsearch.gui.indexer_process import IndexerProcess, launch_daemon
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.workers import PoolRunner
from docsearch.index.db import IndexConnection
from docsearch.platform.opener import default_opener
from docsearch.services.container import Container, build_container
from docsearch.services.daemon import DaemonState, clear_stop, daemon_state, request_stop
from docsearch.services.export import ExportService
from docsearch.services.indexing import open_default_index
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService, default_index_exists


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


def build_gui_container(settings: Settings) -> GuiContainer:
    """Build the services, the view models and the UI text catalog. Reads no user files."""
    container = build_container(settings)
    indexer = IndexerProcess(
        launcher=launch_daemon,
        state=_current_daemon_state,
        stop=_request_stop,
        reset=_clear_stop,
    )
    shell = ShellViewModel(status=container.status, indexer=indexer)
    catalog = load_catalog()
    search = build_search_view_model(container.search, container.status, catalog)
    preview = PreviewViewModel(service=container.preview, runner=PoolRunner())
    actions = build_actions_view_model(container, search)
    return GuiContainer(
        container=container,
        indexer=indexer,
        shell=shell,
        search=search,
        catalog=catalog,
        preview=preview,
        actions=actions,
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
    service: SearchService, status: StatusService, catalog: Catalog
) -> SearchViewModel:
    """The search window's view model: searches run on the thread pool, never the UI thread."""
    return SearchViewModel(
        service=service,
        status=status,
        index_exists=default_index_exists,
        catalog=catalog,
        runner=PoolRunner(),
    )


def _with_existing_index[T](action: Callable[[IndexConnection], T], missing: T) -> T:
    """Run ``action`` on the index connection; return ``missing`` when no index file exists."""
    if not default_index_exists():
        return missing
    conn = open_default_index()
    try:
        return action(conn)
    finally:
        conn.close()


def _current_daemon_state() -> DaemonState:
    return _with_existing_index(daemon_state, DaemonState.STOPPED)


def _request_stop() -> None:
    _with_existing_index(request_stop, None)


def _clear_stop() -> None:
    _with_existing_index(clear_stop, None)
