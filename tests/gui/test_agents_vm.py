"""The AI agents section's view model (M12-T05): switch, apps, consent flows, snippets. No Qt.

The service is a fake that records every call. The agent app names are synthetic.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION, AgentAccess, AgentClient, AgentClientState
from docsearch.gui.container import build_gui_container
from docsearch.gui.viewmodels.agents_vm import (
    AgentsError,
    AgentsViewModel,
    AgentWarning,
    ConsentAction,
)
from docsearch.services.agent_access import AgentAccessError, AgentClientNotFoundError
from docsearch.services.agent_setup import LaunchCommand
from tests.gui.search_fakes import DeferredRunner, sync_runner

NOW = datetime(2026, 1, 1, 9, 0, tzinfo=UTC)
APP = "Example Agent"
HELPER = "local-helper"


def _client(
    name: str, state: AgentClientState, *, text: bool = False, used: bool = False
) -> AgentClient:
    return AgentClient(
        name=name,
        version_seen="0.1",
        state=state,
        text_allowed=text,
        first_seen=NOW,
        approved_at=NOW if state is AgentClientState.APPROVED else None,
        last_used=NOW if used else None,
    )


class FakeAgents:
    """Holds the switch and the apps; records every call and every read of the switch."""

    def __init__(self, clients: list[AgentClient], *, enabled: bool = False) -> None:
        self.clients_list = clients
        self.enabled = enabled
        self.warning_ok = True
        self.calls: list[tuple[object, ...]] = []
        self.reads = 0
        self.fail_with: DocSearchError | None = None

    def _act(self, call: tuple[object, ...]) -> None:
        self.calls.append(call)
        if self.fail_with is not None:
            raise self.fail_with

    def is_enabled(self) -> bool:
        self.reads += 1
        return self.enabled

    def warning_current(self) -> bool:
        return self.warning_ok

    def enable(self, accepted_version: int | None) -> None:
        self._act(("enable", accepted_version))
        self.enabled = True

    def disable(self) -> None:
        self._act(("disable",))
        self.enabled = False

    def clients(self) -> tuple[AgentClient, ...]:
        return tuple(self.clients_list)

    def approve(self, name: str, *, allow_text: bool, accepted_version: int | None) -> AgentClient:
        self._act(("approve", name, allow_text, accepted_version))
        return _client(name, AgentClientState.APPROVED, text=allow_text)

    def remove_text(self, name: str) -> AgentClient:
        self._act(("remove_text", name))
        return _client(name, AgentClientState.APPROVED)

    def revoke(self, name: str) -> AgentClient:
        self._act(("revoke", name))
        return _client(name, AgentClientState.REVOKED)


def _vm(fake: FakeAgents) -> AgentsViewModel:
    return AgentsViewModel(fake, runner=sync_runner)


def _apps() -> list[AgentClient]:
    return [
        _client(APP, AgentClientState.PENDING),
        _client(HELPER, AgentClientState.APPROVED, text=True, used=True),
        _client("Other Agent", AgentClientState.APPROVED),
        _client("Old Agent", AgentClientState.REVOKED),
    ]


def test_refresh_reads_switch_and_rows_and_counts_pending() -> None:
    fake = FakeAgents(_apps(), enabled=True)
    vm = _vm(fake)
    assert vm.state.loaded is False
    vm.refresh()
    state = vm.state
    assert state.loaded is True
    assert state.enabled is True
    assert state.warning_current is True
    assert [row.name for row in state.rows] == [APP, HELPER, "Other Agent", "Old Agent"]
    assert state.pending_count == 1
    assert state.rows[1].state is AgentClientState.APPROVED
    assert state.rows[1].version == "0.1"
    assert state.rows[1].last_used == NOW
    assert state.rows[0].last_used is None


def test_row_access_is_text_details_or_none() -> None:
    vm = _vm(FakeAgents(_apps()))
    vm.refresh()
    access = [row.access for row in vm.state.rows]
    assert access == [AgentAccess.NONE, AgentAccess.TEXT, AgentAccess.DETAILS, AgentAccess.NONE]


def test_enable_needs_the_warning_flow() -> None:
    fake = FakeAgents([])
    vm = _vm(fake)
    assert vm.accept_warning(True) is False
    assert fake.calls == []

    vm.start_enable()
    assert vm.current_warning is AgentWarning.CLOUD
    assert vm.accept_warning(False) is False
    assert fake.calls == []
    assert vm.consent is not None
    assert vm.consent.action is ConsentAction.ENABLE

    assert vm.accept_warning(True) is True
    assert fake.calls == [("enable", WARNING_VERSION)]
    assert vm.consent is None
    assert vm.state.enabled is True


def test_cancel_consent_calls_nothing() -> None:
    fake = FakeAgents([_client(APP, AgentClientState.PENDING)])
    vm = _vm(fake)
    vm.start_approve(APP, allow_text=True)
    vm.cancel_consent()
    assert vm.consent is None
    assert vm.current_warning is None
    assert vm.accept_warning(True) is False
    assert fake.calls == []


def test_approve_details_needs_the_cloud_warning_only() -> None:
    fake = FakeAgents([_client(APP, AgentClientState.PENDING)])
    vm = _vm(fake)
    vm.start_approve(APP, allow_text=False)
    assert vm.current_warning is AgentWarning.CLOUD
    assert vm.accept_warning(True) is True
    assert fake.calls == [("approve", APP, False, WARNING_VERSION)]
    assert vm.consent is None


def test_approve_with_text_needs_the_second_warning() -> None:
    fake = FakeAgents([_client(APP, AgentClientState.PENDING)])
    vm = _vm(fake)
    vm.start_approve(APP, allow_text=True)
    assert vm.accept_warning(True) is True
    assert vm.current_warning is AgentWarning.TEXT
    assert fake.calls == []

    assert vm.accept_warning(False) is False
    assert vm.current_warning is AgentWarning.TEXT
    assert fake.calls == []

    assert vm.accept_warning(True) is True
    assert fake.calls == [("approve", APP, True, WARNING_VERSION)]
    assert vm.consent is None


def test_disable_and_revoke_call_the_service_and_refresh() -> None:
    fake = FakeAgents(_apps(), enabled=True)
    vm = _vm(fake)
    vm.disable()
    assert fake.calls == [("disable",)]
    assert vm.state.enabled is False
    reads_after_disable = fake.reads

    vm.revoke(HELPER)
    assert fake.calls == [("disable",), ("revoke", HELPER)]
    assert fake.reads > reads_after_disable


def test_unknown_app_sets_not_found() -> None:
    fake = FakeAgents(_apps())
    vm = _vm(fake)
    vm.refresh()
    fake.fail_with = AgentClientNotFoundError("no agent app with that name has connected")
    vm.revoke("Unknown Agent")
    assert vm.error is AgentsError.NOT_FOUND

    fake.fail_with = None
    vm.revoke(HELPER)
    assert vm.error is None


def test_other_error_sets_failed_and_keeps_state() -> None:
    fake = FakeAgents(_apps(), enabled=True)
    vm = _vm(fake)
    vm.refresh()
    before = vm.state
    fake.fail_with = AgentAccessError("synthetic failure")
    vm.disable()
    assert vm.error is AgentsError.FAILED
    assert vm.state.rows == before.rows
    assert vm.state.loaded is True


def test_tick_visible_reads_every_tick() -> None:
    fake = FakeAgents([])
    vm = _vm(fake)
    for _ in range(5):
        vm.tick(visible=True)
    assert fake.reads == 5


def test_tick_hidden_reads_on_first_and_every_tenth_tick_only() -> None:
    fake = FakeAgents([])
    vm = _vm(fake)
    for _ in range(25):
        vm.tick(visible=False)
    assert fake.reads == 3
    assert vm.state.loaded is True


def test_refresh_in_flight_is_not_doubled() -> None:
    fake = FakeAgents(_apps(), enabled=True)
    runner = DeferredRunner()
    vm = AgentsViewModel(fake, runner=runner)
    vm.refresh()
    vm.refresh()
    vm.tick(visible=True)
    assert len(runner.jobs) == 1
    runner.run_at(0)
    assert vm.state.loaded is True
    # The refreshes asked for during the read give exactly one more read, not three.
    assert len(runner.jobs) == 1
    vm.refresh()
    assert len(runner.jobs) == 1


def test_an_action_during_a_read_is_read_after_it() -> None:
    fake = FakeAgents(_apps(), enabled=True)
    runner = DeferredRunner()
    vm = AgentsViewModel(fake, runner=runner)
    vm.refresh()  # job 0: a read, still running
    vm.disable()  # job 1: the action
    runner.run_at(1)  # the action ends while the read runs; its refresh must not be lost
    assert len(runner.jobs) == 1
    runner.run_at(0)  # the old read ends and starts the follow-up read
    assert len(runner.jobs) == 1
    runner.run_at(0)
    assert vm.state.enabled is False
    assert runner.jobs == []


def test_subscribers_are_notified_on_change() -> None:
    vm = _vm(FakeAgents([]))
    seen: list[int] = []
    unsubscribe = vm.subscribe(lambda: seen.append(1))
    vm.refresh()
    after_refresh = len(seen)
    assert after_refresh > 0
    vm.start_enable()
    assert len(seen) > after_refresh
    unsubscribe()
    count = len(seen)
    vm.cancel_consent()
    assert len(seen) == count


def test_connect_snippets_use_the_launch_command() -> None:
    command = LaunchCommand("D:/Tools/docsearch.exe", ("mcp", "serve"))
    vm = AgentsViewModel(FakeAgents([]), runner=sync_runner, launch=lambda: command)
    snippets = vm.connect_snippets()
    desktop = json.loads(snippets.desktop)
    assert desktop["mcpServers"]["docsearch"]["command"] == "D:/Tools/docsearch.exe"
    assert snippets.code == 'claude mcp add docsearch -- "D:/Tools/docsearch.exe" mcp serve'
    generic = json.loads(snippets.generic)
    assert generic["transport"] == "stdio"
    assert generic["args"] == ["mcp", "serve"]


def test_hidden_every_must_be_positive() -> None:
    with pytest.raises(ValueError):
        AgentsViewModel(FakeAgents([]), hidden_every=0)


def test_container_builds_agents_view_model(isolated_data_dir: Path, tmp_path: Path) -> None:
    roots = tmp_path / "roots"
    roots.mkdir()
    config_file = tmp_path / "config.toml"
    write_settings(Settings(roots=(roots,)), config_file)
    gui = build_gui_container(load_settings(config_file), config_file=config_file)
    assert isinstance(gui.agents, AgentsViewModel)
    assert gui.agents.state.loaded is False
    assert "--config" in gui.agents.connect_snippets().code
