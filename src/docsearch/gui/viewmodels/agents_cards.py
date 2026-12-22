"""What one agent app card shows and which of its switches are on (M14-T17). No Qt.

The two switches of a card are plain on/off values; the page turns a change into the action
(approve, approve with text, remove text, revoke) and this module only says what is on.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from docsearch.domain.agent import AgentAccess, AgentClientState
from docsearch.gui.viewmodels.agents_types import AgentRow


@dataclass(frozen=True, slots=True)
class AppCard:
    """One card of the AI agents section.

    Attributes:
        name: The app's name as it connected (shown as plain text only).
        version: The version the app reported.
        state: Pending, approved or revoked; drives the status pill.
        last_used: When the app last made a call, or ``None``.
        details_on: The file-details switch: on only for an approved app.
        text_on: The document-text switch: on only for an approved app with text.
        text_enabled: The text switch can be changed only while the details switch is on.
        revocable: The app can lose or be refused access: approved or pending, not revoked.
    """

    name: str
    version: str
    state: AgentClientState
    last_used: datetime | None
    details_on: bool
    text_on: bool
    text_enabled: bool
    revocable: bool


def card_for(row: AgentRow) -> AppCard:
    """The card of one agent app row."""
    approved = row.state is AgentClientState.APPROVED
    return AppCard(
        name=row.name,
        version=row.version,
        state=row.state,
        last_used=row.last_used,
        details_on=approved,
        text_on=approved and row.access is AgentAccess.TEXT,
        text_enabled=approved,
        revocable=row.state is not AgentClientState.REVOKED,
    )


def cards_for(rows: tuple[AgentRow, ...]) -> tuple[AppCard, ...]:
    """The cards of all rows, in the order of the rows (the service order: pending first)."""
    return tuple(card_for(row) for row in rows)
