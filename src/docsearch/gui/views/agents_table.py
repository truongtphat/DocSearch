"""Texts and button rules of the AI agents table (M12-T06). No widgets here, so tests can read it.

The page shows the rows of ``AgentsViewModel.state``; this module only turns a row into the
cell texts and says which action buttons a selected row allows.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Final

from docsearch.domain.agent import AgentAccess, AgentClientState
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import AgentRow

TABLE_HEADER_KEYS: Final[tuple[str, ...]] = (
    "agents.col_name",
    "agents.col_version",
    "agents.col_state",
    "agents.col_access",
    "agents.col_last_used",
)
STATE_KEYS: Final[dict[AgentClientState, str]] = {
    AgentClientState.PENDING: "agents.state_pending",
    AgentClientState.APPROVED: "agents.state_approved",
    AgentClientState.REVOKED: "agents.state_revoked",
}
ACCESS_KEYS: Final[dict[AgentAccess, str]] = {
    AgentAccess.NONE: "agents.access_none",
    AgentAccess.DETAILS: "agents.access_details",
    AgentAccess.TEXT: "agents.access_text",
}
LAST_USED_FORMAT: Final = "%Y-%m-%d %H:%M"


@dataclass(frozen=True, slots=True)
class RowActions:
    """Which action buttons are enabled for the selected row."""

    approve: bool
    allow_text: bool
    revoke: bool


NO_ACTIONS: Final = RowActions(approve=False, allow_text=False, revoke=False)


def last_used_text(last_used: datetime | None, catalog: Catalog) -> str:
    """The last call as local ``YYYY-MM-DD HH:MM``, or the "never" text."""
    if last_used is None:
        return catalog.t("agents.never")
    return last_used.astimezone().strftime(LAST_USED_FORMAT)


def row_cells(row: AgentRow, catalog: Catalog) -> tuple[str, ...]:
    """The five cell texts of one row, in the order of ``TABLE_HEADER_KEYS``."""
    return (
        row.name,
        row.version,
        catalog.t(STATE_KEYS[row.state]),
        catalog.t(ACCESS_KEYS[row.access]),
        last_used_text(row.last_used, catalog),
    )


def actions_for(row: AgentRow | None) -> RowActions:
    """Approve for pending or revoked apps; Allow text unless text is on; Revoke if not revoked."""
    if row is None:
        return NO_ACTIONS
    return RowActions(
        approve=row.state in (AgentClientState.PENDING, AgentClientState.REVOKED),
        allow_text=row.access is not AgentAccess.TEXT,
        revoke=row.state in (AgentClientState.APPROVED, AgentClientState.PENDING),
    )
