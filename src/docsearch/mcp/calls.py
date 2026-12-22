"""The rules for one ``tools/call``: rate limit, agent name, access, tool and failures (M12-T03).

Every refusal and failure is a tool result with ``isError`` true, never a JSON-RPC error. The
texts are fixed; a failure logs the exception class name only.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final

from docsearch.agent_tools.base import ToolRegistry
from docsearch.domain.agent import AccessDecision, AgentAccess, AgentRefusal
from docsearch.mcp.limits import CallRateLimiter
from docsearch.mcp.protocol import ClientInfo
from docsearch.services.agent_access import (
    AgentAccessService,
    InvalidAgentNameError,
    refusal_message,
)

NO_NAME_MESSAGE: Final = (
    "This agent app did not send its name, so DocSearch cannot ask you to approve it. "
    "Use an agent app that sends its name (MCP clientInfo)."
)
RATE_MESSAGE: Final = "Too many calls. Wait a few seconds and try again."
FAILED_MESSAGE: Final = "DocSearch could not run this tool. See the DocSearch log."
RATE_LABEL: Final = "rate_limited"

_LOG = logging.getLogger("docsearch.mcp")


@dataclass(frozen=True, slots=True)
class CallOutcome:
    """What a tool call gives the reply, the audit line and the recent activity.

    ``label`` is the audit outcome: ok, error, refused:<reason>, refused:no_name,
    rate_limited or failed. ``allowed`` is True only when access was given and the tool is one
    that this access may use; a permitted tool that ends in an error is still allowed.
    """

    data: dict[str, object]
    is_error: bool
    label: str
    count: int
    text: bool
    allowed: bool


def error_outcome(message: str, label: str, *, allowed: bool) -> CallOutcome:
    """A refused or failed call: an error result with a fixed message and no content."""
    return CallOutcome({"error": message}, True, label, 0, False, allowed)


def failed_outcome(exc: Exception, *, allowed: bool) -> CallOutcome:
    """A call that could not run: the fixed message; only the exception's class name is logged."""
    _LOG.error("agent tool failed: %s", type(exc).__name__)
    return error_outcome(FAILED_MESSAGE, "failed", allowed=allowed)


class ToolCalls:
    """Runs one ``tools/call`` after the session has parsed it. Access is decided every time."""

    def __init__(
        self,
        registry: ToolRegistry,
        access: AgentAccessService,
        limiter: CallRateLimiter,
    ) -> None:
        self._registry = registry
        self._access = access
        self._limiter = limiter

    def run(self, name: str, arguments: Mapping[str, object], client: ClientInfo) -> CallOutcome:
        """Check the limit, the agent name and the access, then run the tool."""
        if not self._limiter.allow():
            return error_outcome(RATE_MESSAGE, RATE_LABEL, allowed=False)
        if client.name is None:
            return error_outcome(NO_NAME_MESSAGE, "refused:no_name", allowed=False)
        try:
            decision = self._access.decide(client.name)
        except InvalidAgentNameError:
            return error_outcome(NO_NAME_MESSAGE, "refused:no_name", allowed=False)
        except Exception as exc:  # the database may be busy; the call fails, the server does not
            return failed_outcome(exc, allowed=False)
        if decision.access is AgentAccess.NONE:
            return _refused(client.name, decision)
        return self._execute(name, arguments, decision.access, client.name)

    def _execute(
        self,
        name: str,
        arguments: Mapping[str, object],
        access: AgentAccess,
        agent: str,
    ) -> CallOutcome:
        allowed = self._permitted(name, access)
        try:
            result = self._registry.call(name, arguments, access)
            self._access.touch(agent)
        except Exception as exc:  # a tool bug must not end the server
            return failed_outcome(exc, allowed=allowed)
        label = "error" if result.is_error else "ok"
        return CallOutcome(
            dict(result.data), result.is_error, label, result.count, result.text_returned, allowed
        )

    def _permitted(self, name: str, access: AgentAccess) -> bool:
        """True when the tool is one that this access may list and call."""
        return any(tool.name == name for tool in self._registry.listed(access))


def _refused(agent: str, decision: AccessDecision) -> CallOutcome:
    refusal: AgentRefusal | None = decision.refusal
    if refusal is None:
        return error_outcome(FAILED_MESSAGE, "failed", allowed=False)
    return error_outcome(refusal_message(refusal, agent), f"refused:{refusal.value}", allowed=False)
