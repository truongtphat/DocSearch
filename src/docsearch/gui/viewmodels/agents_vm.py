"""The AI agents settings section's view model (M12-T05, D-086, D-094). No Qt.

It shows the on/off switch, the agent apps with a pending count for the top-bar badge, and the
"How to connect" snippets. Enabling access and approving an app with text go through a consent
flow: each warning must be accepted in turn, and only then does the service call run. The
service still checks the accepted warning version itself. Reads happen through the runner; while
the app is hidden only every ``hidden_every``-th shell tick reads.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import datetime
from enum import StrEnum
from typing import Final, Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.observable import Observable
from docsearch.domain.agent import WARNING_VERSION, AgentAccess, AgentClient, AgentClientState
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.services.agent_access import AgentClientNotFoundError
from docsearch.services.agent_setup import (
    LaunchCommand,
    code_snippet,
    desktop_snippet,
    generic_snippet,
    running_launch_command,
)

HIDDEN_EVERY: Final = 10

_LOG = logging.getLogger("docsearch.agents")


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


@dataclass(frozen=True, slots=True)
class _Reading:
    enabled: bool
    warning_current: bool
    clients: tuple[AgentClient, ...]


def _access(client: AgentClient) -> AgentAccess:
    if client.state is not AgentClientState.APPROVED:
        return AgentAccess.NONE
    return AgentAccess.TEXT if client.text_allowed else AgentAccess.DETAILS


def _row(client: AgentClient) -> AgentRow:
    return AgentRow(
        name=client.name,
        version=client.version_seen,
        state=client.state,
        access=_access(client),
        last_used=client.last_used,
    )


def _attempt(work: Callable[[], object]) -> AgentsError | None:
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


class AgentsViewModel:
    """The AI agents section: the switch, the app list, the consent flows and the snippets."""

    def __init__(
        self,
        service: AgentSource,
        *,
        runner: Runner = run_now,
        launch: Callable[[], LaunchCommand] = lambda: running_launch_command(None),
        hidden_every: int = HIDDEN_EVERY,
    ) -> None:
        if hidden_every < 1:
            raise ValueError("hidden_every must be at least 1")
        self._service = service
        self._runner = runner
        self._launch = launch
        self._every = hidden_every
        self._hidden_ticks = 0
        self._busy = False
        self._again = False
        self._state = AgentsState(
            enabled=False, warning_current=False, rows=(), pending_count=0, loaded=False
        )
        self._consent: Consent | None = None
        self._error: AgentsError | None = None
        self._changed: Observable[None] = Observable()

    # --- what the view shows ------------------------------------------------------------

    @property
    def state(self) -> AgentsState:
        """The switch and the app list, as read by the last refresh."""
        return self._state

    @property
    def consent(self) -> Consent | None:
        """The consent flow in progress, or ``None``."""
        return self._consent

    @property
    def current_warning(self) -> AgentWarning | None:
        """The warning to show now, or ``None`` when no flow is in progress."""
        if self._consent is None or not self._consent.warnings:
            return None
        return self._consent.warnings[0]

    @property
    def error(self) -> AgentsError | None:
        """Why the last action failed; cleared when the next action starts."""
        return self._error

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after the state, consent or error changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def connect_snippets(self) -> ConnectSnippets:
        """The "How to connect" snippets for the program that is running now."""
        cmd = self._launch()
        return ConnectSnippets(
            desktop=desktop_snippet(cmd), code=code_snippet(cmd), generic=generic_snippet(cmd)
        )

    # --- reads --------------------------------------------------------------------------

    def refresh(self) -> None:
        """Read the switch and the app list through the runner; a read in flight is not doubled.

        A refresh asked for while a read runs is done once that read ends, so a change made by
        an action is never left unread.
        """
        if self._busy:
            self._again = True
            return
        self._busy = True
        self._runner(lambda: guarded(self._read), self._apply_read)

    def tick(self, *, visible: bool) -> None:
        """Called on every shell tick: read when visible; when hidden, only every Nth tick."""
        if visible:
            self.refresh()
            return
        self._hidden_ticks += 1
        if (self._hidden_ticks - 1) % self._every == 0:
            self.refresh()

    def _read(self) -> _Reading:
        return _Reading(
            enabled=self._service.is_enabled(),
            warning_current=self._service.warning_current(),
            clients=self._service.clients(),
        )

    def _apply_read(self, reading: _Reading | None) -> None:
        self._busy = False
        if reading is not None:
            self._store(reading)
        if self._again:
            self._again = False
            self.refresh()

    def _store(self, reading: _Reading) -> None:
        rows = tuple(_row(client) for client in reading.clients)
        self._state = AgentsState(
            enabled=reading.enabled,
            warning_current=reading.warning_current,
            rows=rows,
            pending_count=sum(1 for row in rows if row.state is AgentClientState.PENDING),
            loaded=True,
        )
        self._changed.notify(None)

    # --- the switch -----------------------------------------------------------------------

    def start_enable(self) -> None:
        """Begin turning agent access on: the cloud warning comes first."""
        self._set_consent(Consent(ConsentAction.ENABLE, None, False, (AgentWarning.CLOUD,)))

    def start_approve(self, name: str, *, allow_text: bool) -> None:
        """Begin approving an agent app; with text, the text warning comes after the cloud one."""
        warnings = (AgentWarning.CLOUD, AgentWarning.TEXT) if allow_text else (AgentWarning.CLOUD,)
        self._set_consent(Consent(ConsentAction.APPROVE, name, allow_text, warnings))

    def accept_warning(self, understood: bool) -> bool:
        """Answer the warning shown now. ``False`` when nothing is pending or it was not accepted.

        Accepting the last warning runs the action, which is the only path to the service call.
        """
        consent = self._consent
        if consent is None or not understood:
            return False
        remaining = consent.warnings[1:]
        if remaining:
            self._set_consent(replace(consent, warnings=remaining))
            return True
        self._set_consent(None)
        self._run_consent(consent)
        return True

    def cancel_consent(self) -> None:
        """Drop the consent flow in progress. Nothing is called."""
        if self._consent is not None:
            self._set_consent(None)

    def disable(self) -> None:
        """Switch agent access off, then read again. Approved apps keep their approval."""
        self._act(self._service.disable)

    # --- apps -----------------------------------------------------------------------------

    def revoke(self, name: str) -> None:
        """Revoke an agent app, then read again."""
        self._act(lambda: self._service.revoke(name))

    def _run_consent(self, consent: Consent) -> None:
        name = consent.name
        if name is None:
            self._act(lambda: self._service.enable(WARNING_VERSION))
            return
        allow_text = consent.allow_text
        self._act(
            lambda: self._service.approve(
                name, allow_text=allow_text, accepted_version=WARNING_VERSION
            )
        )

    def _act(self, work: Callable[[], object]) -> None:
        self._set_error(None)
        self._runner(lambda: _attempt(work), self._finish_action)

    def _finish_action(self, error: AgentsError | None) -> None:
        self._set_error(error)
        self.refresh()

    def _set_consent(self, consent: Consent | None) -> None:
        self._consent = consent
        self._changed.notify(None)

    def _set_error(self, error: AgentsError | None) -> None:
        self._error = error
        self._changed.notify(None)
