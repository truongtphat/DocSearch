"""The AI agents badge in the top bar and the hidden read of the main window (M12-T06).

The main window is real; the search and shell view models run on the fakes the other window
tests use. The agent view model is real over ``FakeAgents``. Agent app names are synthetic.
"""

from __future__ import annotations

import pytest
from pytestqt.qtbot import QtBot

from docsearch.domain.agent import AgentClient, AgentClientState
from docsearch.gui.i18n import Catalog
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.services.daemon import DaemonState
from docsearch.services.status import StatusService
from tests.gui.search_fakes import FakeSearchService, FakeStatusSource, english_catalog, sync_runner
from tests.gui.test_agents_vm import APP, HELPER, FakeAgents, _client

pytestmark = pytest.mark.gui

TWO_PENDING = [
    _client(APP, AgentClientState.PENDING),
    _client(HELPER, AgentClientState.PENDING),
]


def _window(qtbot: QtBot, catalog: Catalog, agents: AgentsViewModel) -> MainWindow:
    search = SearchViewModel(
        service=FakeSearchService(),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    indexer = IndexerProcess(
        launcher=lambda args: None, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=StatusService(exists=lambda: False), indexer=indexer)
    window = MainWindow(search, shell, catalog, agents=agents)
    qtbot.addWidget(window)
    window.show()
    return window


def _agents(clients: list[AgentClient]) -> tuple[AgentsViewModel, FakeAgents]:
    fake = FakeAgents(clients, enabled=True)
    agents = AgentsViewModel(fake, runner=sync_runner)
    agents.refresh()
    return agents, fake


def test_badge_is_hidden_when_nothing_waits(qtbot: QtBot) -> None:
    agents, _fake = _agents([_client(HELPER, AgentClientState.APPROVED)])
    window = _window(qtbot, english_catalog(), agents)
    assert window.top_bar.agents_badge.isHidden() is True


def test_badge_shows_the_pending_count_with_its_tip(qtbot: QtBot) -> None:
    agents, _fake = _agents(list(TWO_PENDING))
    window = _window(qtbot, english_catalog(), agents)
    badge = window.top_bar.agents_badge
    assert badge.isHidden() is False
    assert badge.text() == "2"
    assert badge.toolTip() == "2 agent app(s) waiting for approval"


def test_badge_hides_again_when_the_pending_apps_are_approved(qtbot: QtBot) -> None:
    agents, fake = _agents(list(TWO_PENDING))
    window = _window(qtbot, english_catalog(), agents)
    fake.clients_list[:] = [_client(APP, AgentClientState.APPROVED)]
    agents.refresh()
    assert window.top_bar.agents_badge.isHidden() is True


def test_badge_tip_follows_the_language(qtbot: QtBot) -> None:
    catalog = english_catalog()
    agents, _fake = _agents(list(TWO_PENDING))
    window = _window(qtbot, catalog, agents)
    catalog.set_language("vi")
    assert window.top_bar.agents_badge.toolTip() == "2 ứng dụng tác nhân đang chờ duyệt"


def test_badge_click_emits_the_signal(qtbot: QtBot) -> None:
    agents, _fake = _agents(list(TWO_PENDING))
    window = _window(qtbot, english_catalog(), agents)
    with qtbot.waitSignal(window.top_bar.badge_clicked, timeout=1000):
        window.top_bar.agents_badge.click()


def test_shell_tick_reads_the_agents_while_hidden(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    agents, _fake = _agents(list(TWO_PENDING))
    calls: list[bool] = []
    original_tick = agents.tick

    def spy(*, visible: bool) -> None:
        calls.append(visible)
        original_tick(visible=visible)

    monkeypatch.setattr(agents, "tick", spy)
    _window(qtbot, english_catalog(), agents)
    qtbot.waitUntil(lambda: bool(calls), timeout=3000)
    assert calls[0] is False
    assert all(visible is False for visible in calls)
