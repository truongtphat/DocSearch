"""Types of the AI agents section's view model (M12-T05, M14-T17). No Qt.

Split from ``agents_vm`` (D-100): the view model re-exports every name here, so existing imports
of ``docsearch.gui.viewmodels.agents_vm`` keep working.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from docsearch.domain.agent import AgentAccess, AgentClient, AgentClientState


class AgentSource(Protocol):
    """The part of ``AgentAccessService`` the agents section uses."""

    def is_enabled(self) -> bool:
        """Whether agent access is switched on."""
        ...

    def warning_current(self) -> bool:
        """Whether the accepted warning is the current version."""
        ...

    def enable(self, accepted_version: int | None) -> None:
        """Switch agent access on; the warning version must be the current one."""
        ...

    def disable(self) -> None:
        """Switch agent access off."""
        ...

    def clients(self) -> tuple[AgentClient, ...]:
        """Every agent app that connected, in the order the service gives."""
        ...

    def approve(self, name: str, *, allow_text: bool, accepted_version: int | None) -> AgentClient:
        """Approve an agent app, with or without document text."""
        ...

    def remove_text(self, name: str) -> AgentClient:
        """Take the text access of an approved agent app away; never gives access."""
        ...

    def revoke(self, name: str) -> AgentClient:
        """Revoke an agent app's access."""
        ...


class AgentWarning(StrEnum):
    """The warnings the user must accept. The GUI maps each to its text."""

    CLOUD = "cloud"
    TEXT = "text"


class ConsentAction(StrEnum):
    """The action a consent flow leads to."""

    ENABLE = "enable"
    APPROVE = "approve"


class AgentsError(StrEnum):
    """Why the last action failed. ``None`` on the view model means it did not fail."""

    NOT_FOUND = "not_found"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class AgentRow:
    """One agent app in the list.

    Attributes:
        name: The app's name as it connected.
        version: The version the app reported (not proof of identity).
        state: Pending, approved or revoked.
        access: Text if approved with text, details if approved, otherwise none.
        last_used: When the app last made a call, or ``None``.
    """

    name: str
    version: str
    state: AgentClientState
    access: AgentAccess
    last_used: datetime | None


@dataclass(frozen=True, slots=True)
class AgentsState:
    """What the agents section shows.

    Attributes:
        enabled: Whether agent access is switched on.
        warning_current: Whether the accepted warning is the current version.
        rows: The agent apps, in the order the service returns them.
        pending_count: Rows waiting for approval: the number on the top-bar badge.
        loaded: False until the first read finished.
    """

    enabled: bool
    warning_current: bool
    rows: tuple[AgentRow, ...]
    pending_count: int
    loaded: bool


@dataclass(frozen=True, slots=True)
class Consent:
    """A consent flow in progress.

    Attributes:
        action: What the flow leads to.
        name: The agent app for an approval; ``None`` for the switch.
        allow_text: Whether the approval includes document text.
        warnings: The warnings still to accept; the first one is the one to show now.
    """

    action: ConsentAction
    name: str | None
    allow_text: bool
    warnings: tuple[AgentWarning, ...]


@dataclass(frozen=True, slots=True)
class ConnectSnippets:
    """The setup snippets of "How to connect" for the three kinds of agent app."""

    desktop: str
    code: str
    generic: str
