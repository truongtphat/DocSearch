"""Agent access domain: enum codes are stored and audited, and AccessDecision pairs are checked."""

from __future__ import annotations

import pytest

from docsearch.domain.agent import (
    CLOUD_WARNING,
    TEXT_WARNING,
    WARNING_VERSION,
    AccessDecision,
    AgentAccess,
    AgentClientState,
    AgentRefusal,
)


def test_state_codes_are_the_stored_strings() -> None:
    assert [state.value for state in AgentClientState] == ["pending", "approved", "revoked"]


def test_access_codes_are_the_stored_strings() -> None:
    assert [access.value for access in AgentAccess] == ["none", "details", "text"]


def test_refusal_codes_are_the_audited_strings() -> None:
    assert [code.value for code in AgentRefusal] == [
        "agents_off",
        "warning_outdated",
        "agent_pending",
        "agent_revoked",
    ]


def test_warning_version_is_at_least_one_and_warnings_are_present() -> None:
    assert WARNING_VERSION >= 1
    assert CLOUD_WARNING
    assert TEXT_WARNING


@pytest.mark.parametrize(
    ("access", "refusal"),
    [
        (AgentAccess.NONE, AgentRefusal.AGENT_PENDING),
        (AgentAccess.DETAILS, None),
        (AgentAccess.TEXT, None),
    ],
)
def test_valid_access_pairs_construct(access: AgentAccess, refusal: AgentRefusal | None) -> None:
    decision = AccessDecision(access, refusal)

    assert decision.access is access
    assert decision.refusal is refusal


def test_none_access_without_refusal_is_rejected() -> None:
    with pytest.raises(ValueError):
        AccessDecision(AgentAccess.NONE, None)


def test_details_access_with_refusal_is_rejected() -> None:
    with pytest.raises(ValueError):
        AccessDecision(AgentAccess.DETAILS, AgentRefusal.AGENTS_OFF)
