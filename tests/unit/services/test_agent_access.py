"""AgentAccessService: the switch, approvals, access decisions and the log (M12-T01, D-086).

Runs on a temporary migrated index with a fake clock. The settings live in an in-memory holder
that plays the config file: ``load`` and ``save`` are injected, so no file is written.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION, AgentAccess, AgentClientState, AgentRefusal
from docsearch.index.migrate import open_migrated_index
from docsearch.services.agent_access import (
    MAX_NAME_LENGTH,
    AgentAccessService,
    AgentClientNotFoundError,
    InvalidAgentNameError,
    WarningNotAcceptedError,
    refusal_message,
)

START = datetime(2026, 4, 1, 9, 0, tzinfo=UTC)
CLIENT = "Example Agent"
OTHER_CLIENT = "local-helper"
VERSION_MARKER = "zqagentmarker"


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.current = START

    def __call__(self) -> datetime:
        return self.current

    def advance(self, seconds: int = 60) -> None:
        self.current = self.current + timedelta(seconds=seconds)


@dataclass
class SettingsHolder:
    """Stands in for config.toml: ``load`` reads it, ``save`` replaces it."""

    value: Settings

    def load(self) -> Settings:
        return self.value

    def save(self, settings: Settings) -> None:
        self.value = settings


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def holder() -> SettingsHolder:
    return SettingsHolder(Settings())


@pytest.fixture
def service(db_path: Path, clock: FakeClock, holder: SettingsHolder) -> AgentAccessService:
    return AgentAccessService(
        load=holder.load,
        save=holder.save,
        connect=lambda: open_migrated_index(db_path),
        clock=clock,
    )


def _set_agents(holder: SettingsHolder, *, enabled: bool, warning_version: int) -> None:
    holder.value = replace(
        holder.value,
        agents=AgentSettings(enabled=enabled, warning_version=warning_version),
    )


# --- the switch ---------------------------------------------------------------------------


@pytest.mark.parametrize("accepted", [None, 0, WARNING_VERSION + 1])
def test_enable_refuses_a_missing_or_wrong_warning_version(
    service: AgentAccessService, holder: SettingsHolder, accepted: int | None
) -> None:
    with pytest.raises(WarningNotAcceptedError):
        service.enable(accepted)

    assert holder.value.agents == AgentSettings()


def test_enable_with_current_version_saves_and_keeps_other_settings(
    service: AgentAccessService, holder: SettingsHolder
) -> None:
    holder.value = Settings(workers=5)

    service.enable(WARNING_VERSION)

    assert holder.value.agents == AgentSettings(enabled=True, warning_version=WARNING_VERSION)
    assert holder.value.workers == 5
    assert service.is_enabled() is True
    assert service.warning_current() is True


def test_disable_keeps_the_accepted_warning_version(
    service: AgentAccessService, holder: SettingsHolder
) -> None:
    service.enable(WARNING_VERSION)

    service.disable()

    assert holder.value.agents == AgentSettings(enabled=False, warning_version=WARNING_VERSION)
    assert service.is_enabled() is False
    assert service.warning_current() is True


def test_warning_current_is_false_for_an_old_version(
    service: AgentAccessService, holder: SettingsHolder
) -> None:
    _set_agents(holder, enabled=True, warning_version=0)

    assert service.warning_current() is False


# --- decisions ----------------------------------------------------------------------------


def _prepare_client(service: AgentAccessService, kind: str) -> None:
    if kind == "unknown":
        return
    service.seen(CLIENT, "1.0")
    if kind == "details":
        service.approve(CLIENT, allow_text=False, accepted_version=WARNING_VERSION)
    elif kind == "text":
        service.approve(CLIENT, allow_text=True, accepted_version=WARNING_VERSION)
    elif kind == "revoked":
        service.approve(CLIENT, allow_text=True, accepted_version=WARNING_VERSION)
        service.revoke(CLIENT)


DecideCase = tuple[bool, bool, str, tuple[AgentAccess, AgentRefusal | None]]


@pytest.mark.parametrize(
    "case",
    [
        # MCP off: always refused, whatever the warning and the client are.
        (False, True, "unknown", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, True, "pending", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, True, "details", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, True, "text", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, True, "revoked", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, False, "unknown", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, False, "pending", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, False, "details", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, False, "text", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        (False, False, "revoked", (AgentAccess.NONE, AgentRefusal.AGENTS_OFF)),
        # MCP on, warning outdated: refused before the client is looked at.
        (True, False, "unknown", (AgentAccess.NONE, AgentRefusal.WARNING_OUTDATED)),
        (True, False, "pending", (AgentAccess.NONE, AgentRefusal.WARNING_OUTDATED)),
        (True, False, "details", (AgentAccess.NONE, AgentRefusal.WARNING_OUTDATED)),
        (True, False, "text", (AgentAccess.NONE, AgentRefusal.WARNING_OUTDATED)),
        (True, False, "revoked", (AgentAccess.NONE, AgentRefusal.WARNING_OUTDATED)),
        # MCP on, warning current: the client decides.
        (True, True, "unknown", (AgentAccess.NONE, AgentRefusal.AGENT_PENDING)),
        (True, True, "pending", (AgentAccess.NONE, AgentRefusal.AGENT_PENDING)),
        (True, True, "details", (AgentAccess.DETAILS, None)),
        (True, True, "text", (AgentAccess.TEXT, None)),
        (True, True, "revoked", (AgentAccess.NONE, AgentRefusal.AGENT_REVOKED)),
    ],
)
def test_decide_table(
    service: AgentAccessService, holder: SettingsHolder, case: DecideCase
) -> None:
    enabled, warning_current, client_kind, expected = case
    _prepare_client(service, client_kind)
    version = WARNING_VERSION if warning_current else 0
    _set_agents(holder, enabled=enabled, warning_version=version)

    decision = service.decide(CLIENT)

    assert (decision.access, decision.refusal) == expected
    assert service.access_for(CLIENT) == expected[0]


def test_revoke_between_two_decisions_is_seen_at_once(
    service: AgentAccessService, holder: SettingsHolder
) -> None:
    service.enable(WARNING_VERSION)
    service.seen(CLIENT, "1.0")
    service.approve(CLIENT, allow_text=False, accepted_version=WARNING_VERSION)
    assert service.access_for(CLIENT) is AgentAccess.DETAILS

    service.revoke(CLIENT)

    assert service.decide(CLIENT).refusal is AgentRefusal.AGENT_REVOKED


def test_settings_changed_by_another_writer_are_seen(
    service: AgentAccessService, holder: SettingsHolder
) -> None:
    service.enable(WARNING_VERSION)
    service.seen(CLIENT, "1.0")
    service.approve(CLIENT, allow_text=True, accepted_version=WARNING_VERSION)
    assert service.access_for(CLIENT) is AgentAccess.TEXT

    _set_agents(holder, enabled=False, warning_version=WARNING_VERSION)

    assert service.decide(CLIENT).refusal is AgentRefusal.AGENTS_OFF


# --- approvals ----------------------------------------------------------------------------


@pytest.mark.parametrize("accepted", [None, 0])
def test_approve_with_old_or_missing_version_changes_nothing(
    service: AgentAccessService, accepted: int | None
) -> None:
    service.seen(CLIENT, "1.0")

    with pytest.raises(WarningNotAcceptedError):
        service.approve(CLIENT, allow_text=True, accepted_version=accepted)

    (client,) = service.clients()
    assert client.state is AgentClientState.PENDING
    assert client.text_allowed is False


def test_approve_unknown_name_raises_not_found(service: AgentAccessService) -> None:
    with pytest.raises(AgentClientNotFoundError):
        service.approve(CLIENT, allow_text=False, accepted_version=WARNING_VERSION)


def test_revoke_unknown_name_raises_not_found(service: AgentAccessService) -> None:
    with pytest.raises(AgentClientNotFoundError):
        service.revoke(CLIENT)


def test_approve_details_then_text_then_revoke_then_approve_again(
    service: AgentAccessService, clock: FakeClock
) -> None:
    first = service.seen(CLIENT, "1.0")
    assert first.state is AgentClientState.PENDING

    details = service.approve(CLIENT, allow_text=False, accepted_version=WARNING_VERSION)
    assert details.state is AgentClientState.APPROVED
    assert details.text_allowed is False
    assert details.approved_at == clock.current

    clock.advance(3600)
    text = service.approve(CLIENT, allow_text=True, accepted_version=WARNING_VERSION)
    assert text.text_allowed is True
    assert text.approved_at == clock.current

    revoked = service.revoke(CLIENT)
    assert revoked.state is AgentClientState.REVOKED
    assert revoked.text_allowed is False

    again = service.approve(CLIENT, allow_text=False, accepted_version=WARNING_VERSION)
    assert again.state is AgentClientState.APPROVED


def test_seen_again_keeps_state_and_updates_version(service: AgentAccessService) -> None:
    service.seen(CLIENT, "1.0")
    service.approve(CLIENT, allow_text=True, accepted_version=WARNING_VERSION)

    again = service.seen(CLIENT, "2.0")

    assert again.state is AgentClientState.APPROVED
    assert again.text_allowed is True
    assert again.version_seen == "2.0"


def test_version_is_cut_to_one_hundred_characters(service: AgentAccessService) -> None:
    client = service.seen(CLIENT, "v" * 150)

    assert client.version_seen == "v" * 100


def test_clients_lists_pending_first(service: AgentAccessService) -> None:
    service.seen(OTHER_CLIENT, "1.0")
    service.seen(CLIENT, "1.0")
    service.approve(OTHER_CLIENT, allow_text=False, accepted_version=WARNING_VERSION)

    names = [client.name for client in service.clients()]

    assert names == [CLIENT, OTHER_CLIENT]


# --- last use -----------------------------------------------------------------------------


def test_touch_sets_last_used_from_the_clock(service: AgentAccessService, clock: FakeClock) -> None:
    service.seen(CLIENT, "1.0")
    clock.advance(120)

    service.touch(CLIENT)

    (client,) = service.clients()
    assert client.last_used == clock.current


def test_touch_unknown_name_is_a_no_op(service: AgentAccessService) -> None:
    service.touch(CLIENT)

    assert service.clients() == ()


# --- names --------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["  ", "x" * (MAX_NAME_LENGTH + 1)])
def test_invalid_names_are_refused(service: AgentAccessService, name: str) -> None:
    with pytest.raises(InvalidAgentNameError):
        service.seen(name, "1.0")


def test_name_is_trimmed_when_stored(service: AgentAccessService) -> None:
    service.seen(" Example Agent ", "1.0")

    (client,) = service.clients()
    assert client.name == "Example Agent"


# --- messages and logs --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("refusal", "needle"),
    [
        (AgentRefusal.AGENTS_OFF, "docsearch mcp enable"),
        (AgentRefusal.WARNING_OUTDATED, "docsearch mcp enable"),
        (AgentRefusal.AGENT_PENDING, CLIENT),
        (AgentRefusal.AGENT_REVOKED, CLIENT),
    ],
)
def test_refusal_messages_say_how_to_fix_it(refusal: AgentRefusal, needle: str) -> None:
    assert needle in refusal_message(refusal, CLIENT)


def test_logs_never_hold_version_text(
    service: AgentAccessService, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.DEBUG):
        service.seen(CLIENT, VERSION_MARKER)
        service.approve(CLIENT, allow_text=True, accepted_version=WARNING_VERSION)
        service.decide(CLIENT)
        service.touch(CLIENT)

    assert VERSION_MARKER not in caplog.text


@pytest.mark.parametrize("refusal", list(AgentRefusal))
def test_refusal_names_the_command_the_user_can_run(
    refusal: AgentRefusal, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Installed, the command line is docsearch-cli (D-074); from source it is docsearch."""
    monkeypatch.delattr("sys.frozen", raising=False)
    assert "run: docsearch mcp " in refusal_message(refusal, "Example Agent")
    monkeypatch.setattr("sys.frozen", True, raising=False)
    installed = refusal_message(refusal, "Example Agent")
    assert "run: docsearch-cli mcp " in installed
    assert "{program}" not in installed
