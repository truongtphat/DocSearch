"""One audit line per tool call, on the ``docsearch.agents.audit`` logger (M12-T03, D-086).

The line holds the client name, the tool name, the outcome, the count and the duration, and
whether document text was returned. It never holds arguments, queries, results or error texts.
"""

from __future__ import annotations

import logging
from typing import Final

from docsearch.services.agent_access import MAX_NAME_LENGTH

AUDIT_LOGGER: Final = "docsearch.agents.audit"
UNKNOWN_TOOL: Final = "unknown"
_NO_CLIENT: Final = "-"

_LOG = logging.getLogger(AUDIT_LOGGER)


def audit_call(
    client: str | None,
    tool: str,
    outcome: str,
    count: int,
    duration_ms: int,
    *,
    text: bool,
) -> None:
    """Log one tool call. ``tool`` must already be the registered name or ``unknown``."""
    _LOG.info(
        "agent call client=%s tool=%s outcome=%s count=%d ms=%d text=%s",
        _client_label(client),
        tool,
        outcome,
        count,
        duration_ms,
        "yes" if text else "no",
    )


def _client_label(client: str | None) -> str:
    """The name on one line, control characters made spaces, cut to the name length limit."""
    if client is None:
        return _NO_CLIENT
    flat = "".join(" " if char < " " else char for char in client).strip()[:MAX_NAME_LENGTH]
    return flat or _NO_CLIENT
