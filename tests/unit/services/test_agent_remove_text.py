"""Taking text access away never gives access (M14-T17)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION, AgentAccess, AgentClientState
from docsearch.index.migrate import open_migrated_index
from docsearch.services.agent_access import AgentAccessService, AgentClientNotFoundError

APP = "Example Agent"


@pytest.fixture
def service(tmp_path: Path) -> AgentAccessService:
    settings = Settings(agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION))
    made = AgentAccessService(
        load=lambda: settings,
        save=lambda _settings: None,
        connect=lambda: open_migrated_index(tmp_path / "index.db"),
        clock=lambda: datetime(2026, 4, 1, 9, 0, tzinfo=UTC),
    )
    made.seen(APP, "1.0")
    return made


def test_an_approved_app_keeps_its_file_details(service: AgentAccessService) -> None:
    service.approve(APP, allow_text=True, accepted_version=WARNING_VERSION)

    client = service.remove_text(APP)

    assert client.state is AgentClientState.APPROVED
    assert service.access_for(APP) is AgentAccess.DETAILS


def test_an_app_revoked_meanwhile_stays_revoked(service: AgentAccessService) -> None:
    service.approve(APP, allow_text=True, accepted_version=WARNING_VERSION)
    service.revoke(APP)

    assert service.remove_text(APP).state is AgentClientState.REVOKED
    assert service.access_for(APP) is AgentAccess.NONE


def test_a_pending_app_stays_pending(service: AgentAccessService) -> None:
    assert service.remove_text(APP).state is AgentClientState.PENDING


def test_an_unknown_app_is_reported(service: AgentAccessService) -> None:
    with pytest.raises(AgentClientNotFoundError):
        service.remove_text("nobody")
