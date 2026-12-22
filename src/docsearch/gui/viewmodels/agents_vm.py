"""The AI agents settings section's view model (M12-T05, D-086, D-094, M14-T17). No Qt.

It shows the on/off switch, the agent apps with a pending count for the top-bar badge, the
recent tool calls and the "How to connect" snippets. Enabling access and approving an app with
text go through a consent flow: each warning must be accepted in turn, and only then does the
service call run. The service still checks the accepted warning version itself. Reads happen
through the runner; while the app is hidden only every ``hidden_every``-th shell tick reads the
switch and the apps, and the recent calls are read only when the page asks for them.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from typing import Final

from docsearch.common.observable import Observable
from docsearch.domain.agent import (
    WARNING_VERSION,
    AgentCall,
    AgentClientState,
)
from docsearch.gui.viewmodels.agents_activity import ActivityPage, activity_page
from docsearch.gui.viewmodels.agents_mapping import Reading, attempt, row_of
from docsearch.gui.viewmodels.agents_types import (
    AgentRow,
    AgentsError,
    AgentSource,
    AgentsState,
    AgentWarning,
    ConnectSnippets,
    Consent,
    ConsentAction,
)
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.services.agent_setup import (
    LaunchCommand,
    code_snippet,
    desktop_snippet,
    generic_snippet,
    running_launch_command,
)

HIDDEN_EVERY: Final = 10

_LOG = logging.getLogger("docsearch.agents")

__all__ = [
    "HIDDEN_EVERY",
    "AgentRow",
    "AgentSource",
    "AgentWarning",
    "AgentsError",
    "AgentsState",
    "AgentsViewModel",
    "ConnectSnippets",
    "Consent",
    "ConsentAction",
]


def _no_calls() -> tuple[AgentCall, ...]:
    return ()


class AgentsViewModel:
    """The AI agents section: the switch, the app list, the recent calls, the consent flows and
    the snippets. ``activity`` gives the recent calls, newest first (none when not given)."""

    def __init__(
        self,
        service: AgentSource,
        *,
        runner: Runner = run_now,
        launch: Callable[[], LaunchCommand] = lambda: running_launch_command(None),
        hidden_every: int = HIDDEN_EVERY,
        activity: Callable[[], tuple[AgentCall, ...]] = _no_calls,
    ) -> None:
        if hidden_every < 1:
            raise ValueError("hidden_every must be at least 1")
        self._service = service
        self._runner = runner
        self._launch = launch
        self._every = hidden_every
        self._activity = activity
        self._hidden_ticks = 0
        self._busy = False
        self._again = False
        self._calls_busy = False
        self._calls: tuple[AgentCall, ...] = ()
        self._calls_index = 0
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
    def activity_page(self) -> ActivityPage:
        """The page of recent calls the page shows now (the last read, newest first)."""
        return activity_page(self._calls, self._calls_index)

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
        """Call ``callback`` after the state, calls, consent or error changed; unsubscribes."""
        return self._changed.subscribe(lambda _none: callback())

    def connect_snippets(self) -> ConnectSnippets:
        """The "How to connect" snippets for the program that is running now."""
        cmd = self._launch()
        return ConnectSnippets(
            desktop=desktop_snippet(cmd), code=code_snippet(cmd), generic=generic_snippet(cmd)
        )

    def turn_activity_page(self, step: int) -> None:
        """Show the page ``step`` pages away from the current one (clamped to the pages)."""
        self._calls_index = self.activity_page.page + step
        self._changed.notify(None)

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

    def refresh_activity(self) -> None:
        """Read the recent calls through the runner. Only the page calls this, while it shows."""
        if self._calls_busy:
            return
        self._calls_busy = True
        self._runner(lambda: guarded(self._activity), self._apply_activity)

    def tick(self, *, visible: bool) -> None:
        """Called on every shell tick: read when visible; when hidden, only every Nth tick."""
        if visible:
            self.refresh()
            return
        self._hidden_ticks += 1
        if (self._hidden_ticks - 1) % self._every == 0:
            self.refresh()

    def _read(self) -> Reading:
        return Reading(
            enabled=self._service.is_enabled(),
            warning_current=self._service.warning_current(),
            clients=self._service.clients(),
        )

    def _apply_read(self, reading: Reading | None) -> None:
        self._busy = False
        if reading is not None:
            self._store(reading)
        if self._again:
            self._again = False
            self.refresh()

    def _store(self, reading: Reading) -> None:
        rows = tuple(row_of(client) for client in reading.clients)
        self._state = AgentsState(
            enabled=reading.enabled,
            warning_current=reading.warning_current,
            rows=rows,
            pending_count=sum(1 for row in rows if row.state is AgentClientState.PENDING),
            loaded=True,
        )
        self._changed.notify(None)

    def _apply_activity(self, calls: tuple[AgentCall, ...] | None) -> None:
        self._calls_busy = False
        if calls is not None:
            self._calls = calls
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

    def remove_text(self, name: str) -> None:
        """Keep an approved app's file details and drop its text access. No warning is needed."""
        self._act(lambda: self._service.remove_text(name))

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
        self._runner(lambda: attempt(work), self._finish_action)

    def _finish_action(self, error: AgentsError | None) -> None:
        self._set_error(error)
        self.refresh()

    def _set_consent(self, consent: Consent | None) -> None:
        self._consent = consent
        self._changed.notify(None)

    def _set_error(self, error: AgentsError | None) -> None:
        self._error = error
        self._changed.notify(None)
