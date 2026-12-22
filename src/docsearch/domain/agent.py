"""AI agent apps that may use DocSearch through MCP (M12-T01, D-086).

Enum values are stored in the database (``agent_clients``) and in audit lines. Never rename a
value. ``WARNING_VERSION`` is bumped whenever a warning text changes, so that users accept it
again. The warning texts are English sources; the GUI translates them.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Final

# Bump when CLOUD_WARNING or TEXT_WARNING changes: users must accept again.
WARNING_VERSION: Final = 1

CLOUD_WARNING: Final = (
    "DocSearch works offline and never sends your documents anywhere. An AI agent you connect "
    "is different: if it uses a cloud AI model (for example Claude, ChatGPT or Gemini), everything "
    "DocSearch gives it is sent over the internet to that AI provider. This includes file names, "
    "folders, pages and dates, and document text if you allow it. DocSearch cannot see, control or "
    "delete what the provider receives. Connect only agent apps you trust. "
    "Allow document text only "
    "for agents that run a local model or that your company has approved."
)

TEXT_WARNING: Final = (
    "Allow document text? This agent app will receive the text of your documents: search snippets "
    "and whole pages. If it uses a cloud AI model, that text is sent over the internet to the AI "
    "provider. DocSearch cannot hide sensitive parts, see or delete what the provider receives. "
    "Allow this only for an agent that runs a local model or that your company has approved for "
    "these documents."
)


class AgentClientState(StrEnum):
    """Approval state of an agent app. Stored in ``agent_clients.state``."""

    PENDING = "pending"
    APPROVED = "approved"
    REVOKED = "revoked"


class AgentAccess(StrEnum):
    """What an agent app may get: nothing, file details, or details with document text."""

    NONE = "none"
    DETAILS = "details"
    TEXT = "text"


class AgentRefusal(StrEnum):
    """Why a tool call is refused. Persisted in audit lines and translated: never rename a code."""

    AGENTS_OFF = "agents_off"
    WARNING_OUTDATED = "warning_outdated"
    AGENT_PENDING = "agent_pending"
    AGENT_REVOKED = "agent_revoked"


@dataclass(frozen=True, slots=True)
class AgentClient:
    """One agent app as DocSearch knows it. Times are timezone-aware UTC."""

    name: str
    version_seen: str
    state: AgentClientState
    text_allowed: bool
    first_seen: datetime
    approved_at: datetime | None
    last_used: datetime | None


ACTIVITY_LIMIT: Final = 200  # recent tool calls kept in agent_activity (M14-T17)


@dataclass(frozen=True, slots=True)
class AgentCall:
    """One recorded tool call: when, which app (cleaned label), which tool, and whether it was
    allowed. Nothing a client sent beyond these four values is kept."""

    at: datetime
    client: str
    tool: str
    allowed: bool


@dataclass(frozen=True, slots=True)
class AccessDecision:
    """The access an agent app gets now, and the refusal when it gets none."""

    access: AgentAccess
    refusal: AgentRefusal | None  # None exactly when access is not NONE

    def __post_init__(self) -> None:
        if (self.access is AgentAccess.NONE) != (self.refusal is not None):
            raise ValueError("a refusal is given exactly when access is none")
