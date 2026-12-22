"""Pure helpers of the AI agents view model (M12-T05, M14-T17). No Qt.

They map service values to view values and run one action with its failure code. Split from
``agents_vm`` to keep that module under its size limit; nothing here holds state.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from docsearch.common.errors import DocSearchError
from docsearch.domain.agent import AgentAccess, AgentClient, AgentClientState
from docsearch.gui.viewmodels.agents_types import AgentRow, AgentsError
from docsearch.services.agent_access import AgentClientNotFoundError

_LOG = logging.getLogger("docsearch.agents")


@dataclass(frozen=True, slots=True)
class Reading:
    """What one refresh read: the switch and the apps, before they become view values."""

    enabled: bool
    warning_current: bool
    clients: tuple[AgentClient, ...]


def access_of(client: AgentClient) -> AgentAccess:
    """The access an app shows: none unless approved; text or details by its text flag."""
    if client.state is not AgentClientState.APPROVED:
        return AgentAccess.NONE
    return AgentAccess.TEXT if client.text_allowed else AgentAccess.DETAILS


def row_of(client: AgentClient) -> AgentRow:
    """The list row of one agent app."""
    return AgentRow(
        name=client.name,
        version=client.version_seen,
        state=client.state,
        access=access_of(client),
        last_used=client.last_used,
    )


def attempt(work: Callable[[], object]) -> AgentsError | None:
    """Run one action; a failure gives its code. Only the class name is logged."""
    try:
        work()
    except AgentClientNotFoundError as exc:
        _LOG.warning("agent action failed: %s", type(exc).__name__)
        return AgentsError.NOT_FOUND
    except DocSearchError as exc:
        _LOG.warning("agent action failed: %s", type(exc).__name__)
        return AgentsError.FAILED
    return None
