"""The view models of the desktop app that are built from the container's services (M14-T09:
moved out of ``container.py`` to keep that module under 300 lines; the names are re-exported there).

Each builder takes the services it needs and starts no thread; the view models run their work on
the thread pool themselves.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.gui.actions import ActionsViewModel, QtClipboard
from docsearch.gui.config_io import config_loader, config_saver
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.contracts_vm import ContractsViewModel
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.viewmodels.passage_vm import PassageViewModel
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import RecentRecorder, SearchViewModel, StatusSource
from docsearch.gui.workers import PoolRunner
from docsearch.platform.opener import default_opener
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.agent_setup import running_launch_command
from docsearch.services.container import Container
from docsearch.services.export import ExportService
from docsearch.services.saved_searches import SavedSearchBackend
from docsearch.services.search import SearchService
from docsearch.services.status import default_index_exists


def build_invoices_view_model(container: Container, catalog: Catalog) -> InvoicesViewModel:
    """The Invoices tab's view model (M13-T11): the invoice service, and the opener of the files.

    It reads the index only when the tab is first shown (the view calls ``refresh``). The list
    holds the XML invoices and the PDF and scan records (M15-T34); the answers are the contracts'.
    """
    return InvoicesViewModel(
        source=container.invoice_list,
        answers=container.field_answers,
        opener=container.opening,
        catalog=catalog,
        runner=PoolRunner(),
    )


def build_contracts_view_model(container: Container, catalog: Catalog) -> ContractsViewModel:
    """The Contracts screen's view model (M15-T11): the contract and answer services, the opener.

    Like the invoices, it reads the index only when the screen is first shown (``refresh``).
    """
    return ContractsViewModel(
        source=container.contracts,
        answers=container.field_answers,
        opener=container.opening,
        catalog=catalog,
        runner=PoolRunner(),
    )


def build_passage_view_model(container: Container) -> PassageViewModel:
    """The passage pane of the Contracts screen (M15-T26): the passage service, and the preview
    service for whether Word still has to lay the file out."""
    return PassageViewModel(
        service=container.passages, layout=container.preview, runner=PoolRunner()
    )


def build_agents_view_model(config_file: Path | None) -> AgentsViewModel:
    """The AI agents section (M12-T05): the agent access service on the config file given."""
    service = AgentAccessService(
        load=config_loader(config_file),
        save=config_saver(config_file),
    )
    return AgentsViewModel(
        service,
        runner=PoolRunner(),
        launch=lambda: running_launch_command(
            config_file.absolute() if config_file is not None else None
        ),
        activity=service.recent_calls,
    )


def build_saved_searches_view_model(
    service: SavedSearchBackend, search: SearchViewModel
) -> SavedSearchesViewModel:
    """The saved and recent searches view model (M5-T06); no index means empty lists."""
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
) -> SearchViewModel:
    """The search window's view model: searches run on the thread pool, never the UI thread.

    ``recent`` stores each finished search as a recent one (M5-T06). ``grouped`` is the initial
    grouping of the hits by file (the app always passes True, M14-T25). The chips count the files
    per type (M14-T08).
    """
    return SearchViewModel(
        service=service,
        status=status,
        index_exists=default_index_exists,
        catalog=catalog,
        runner=PoolRunner(),
        recent=recent,
        grouped=grouped,
        counts_enabled=True,
    )
