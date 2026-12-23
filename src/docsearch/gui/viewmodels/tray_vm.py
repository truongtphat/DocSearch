"""Tray icon state, tooltip and the notification rules (M5-T09). No Qt.

``derive_state`` maps the status report, the daemon state and the alert state to one of four
states. ``tray_notices`` decides what to announce when the state changes: a finished run
(WORKING to IDLE) and the first entry into PROBLEM. Routine progress is never announced, and a
run is announced at most once (its key is stored by :class:`AlertService`). The first state
after start is only a baseline, so old failures or an old run do not pop up at start.

The tooltip is the status bar's own sentence (``status_line``), so the wording is written once.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import Protocol

from docsearch.common.observable import Observable
from docsearch.domain.enums import DaemonActivity
from docsearch.domain.status import StatusReport
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import status_line
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.platform.notify import Notifier
from docsearch.services.alerts import AlertState, run_key
from docsearch.services.daemon import DaemonState

BUSY_STEPS = frozenset({DaemonActivity.SCANNING, DaemonActivity.READING, DaemonActivity.FIELDS})


class TrayState(StrEnum):
    """The four looks of the tray icon."""

    IDLE = "idle"
    WORKING = "working"
    PAUSED = "paused"
    PROBLEM = "problem"


@dataclass(frozen=True, slots=True)
class Notice:
    """One notification to show: a catalog key for the body and its parameters.

    ``run_key`` is set for a finished run; it is then stored so the run is never announced twice.
    """

    body_key: str
    params: Mapping[str, object]
    run_key: str | None = None


def derive_state(status: StatusReport, daemon: DaemonState, alerts: AlertState) -> TrayState:
    """The tray state. PROBLEM wins, then PAUSED, then WORKING, else IDLE."""
    if alerts.new_failures > 0 or alerts.daemon_error:
        return TrayState.PROBLEM
    if status.ocr.paused and status.ocr.remaining > 0:
        return TrayState.PAUSED
    if daemon is not DaemonState.STOPPED and status.step in BUSY_STEPS:
        return TrayState.WORKING
    return TrayState.IDLE


def tray_notices(
    previous: TrayState | None,
    state: TrayState,
    status: StatusReport,
    alerts: AlertState,
) -> tuple[Notice, ...]:
    """What to announce for a change from ``previous`` to ``state``; none without a previous."""
    if previous is None:
        return ()
    notices: list[Notice] = []
    finished = _finished_notice(previous, state, status, alerts.notified_run)
    if finished is not None:
        notices.append(finished)
    problem = _problem_notice(previous, state, alerts)
    if problem is not None:
        notices.append(problem)
    return tuple(notices)


def _finished_notice(
    previous: TrayState, state: TrayState, status: StatusReport, notified: str | None
) -> Notice | None:
    if previous is not TrayState.WORKING or state is not TrayState.IDLE:
        return None
    run = status.last_run
    if run is None or run.finished is None:
        return None
    key = run_key(run.started)
    if key == notified:
        return None
    return Notice(
        body_key="notify.finished",
        params={
            "new": f"{run.new:,}",
            "changed": f"{run.changed:,}",
            "deleted": f"{run.deleted:,}",
        },
        run_key=key,
    )


def _problem_notice(previous: TrayState, state: TrayState, alerts: AlertState) -> Notice | None:
    if state is not TrayState.PROBLEM or previous is TrayState.PROBLEM:
        return None
    if alerts.new_failures == 1:
        return Notice(body_key="notify.problem_one", params={})
    if alerts.new_failures > 1:
        return Notice(body_key="notify.problems", params={"count": f"{alerts.new_failures:,}"})
    return Notice(body_key="notify.daemon_error", params={})


def tooltip_text(status: StatusReport, daemon: DaemonState, catalog: Catalog) -> str:
    """The status bar's sentence for the current state, for the tray tooltip."""
    line = status_line(status, daemon, catalog)
    return catalog.t(line.text_key, **line.params)


class AlertSource(Protocol):
    """What the tray reads and writes through :class:`AlertService`."""

    def read(self) -> AlertState:
        """The current alert state."""
        ...

    def mark_problems_seen(self) -> None:
        """The problem list was opened."""
        ...

    def mark_run_notified(self, key: str) -> None:
        """Remember that run ``key`` was announced."""
        ...


class ShellReader(Protocol):
    """The shell state the tray follows (``ShellViewModel`` in the app)."""

    @property
    def state(self) -> ShellState:
        """The state read by the last poll."""
        ...

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` after every poll; returns an unsubscribe function."""
        ...


class TrayViewModel:
    """Follows the shell and the alert state; holds the tray state, tooltip and notifications."""

    def __init__(
        self,
        *,
        shell: ShellReader,
        alerts: AlertSource,
        notifier: Notifier,
        notifications: Callable[[], bool],
        catalog: Catalog,
        runner: Runner = run_now,
    ) -> None:
        self._shell = shell
        self._alerts = alerts
        self._notifier = notifier
        self._notifications = notifications
        self._catalog = catalog
        self._runner = runner
        self._alert_state: AlertState | None = None
        self._polling = False
        self._state: TrayState | None = None
        self._tooltip = ""
        self._changed: Observable[None] = Observable()
        self._unsubscribers = [shell.subscribe(self._on_shell), catalog.subscribe(self._recompute)]

    @property
    def state(self) -> TrayState:
        """The current state; IDLE until the first alert read has finished."""
        return TrayState.IDLE if self._state is None else self._state

    @property
    def tooltip(self) -> str:
        """The status sentence shown when the mouse rests on the tray icon."""
        return self._tooltip

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` when the state or the tooltip changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    def poll(self) -> None:
        """Read the alert state through the runner; a read already in flight is not doubled."""
        if self._polling:
            return
        self._polling = True
        self._runner(lambda: guarded(self._alerts.read), self._apply_alerts)

    def mark_problems_seen(self) -> None:
        """The user opened the problem list: current failures stop counting as new."""
        self._runner(
            lambda: guarded(self._alerts.mark_problems_seen),
            lambda _none: self.poll(),
        )

    def dispose(self) -> None:
        """Stop following the shell and the catalog."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _on_shell(self, _state: ShellState) -> None:
        self._recompute()

    def _apply_alerts(self, alerts: AlertState | None) -> None:
        self._polling = False
        if alerts is None:
            return
        self._alert_state = alerts
        self._recompute()

    def _recompute(self) -> None:
        alerts = self._alert_state
        if alerts is None:
            return
        shell = self._shell.state
        previous = self._state
        state = derive_state(shell.status, shell.daemon, alerts)
        self._state = state
        self._tooltip = tooltip_text(shell.status, shell.daemon, self._catalog)
        if previous is not None:
            self._announce(previous, state, shell.status, alerts)
        self._changed.notify(None)

    def _announce(
        self, previous: TrayState, state: TrayState, status: StatusReport, alerts: AlertState
    ) -> None:
        notices = tray_notices(previous, state, status, alerts)
        if not notices or not self._notifications():
            return
        title = self._catalog.t("app.title")
        for notice in notices:
            self._notifier.notify(title, self._catalog.t(notice.body_key, **notice.params))
            if notice.run_key is not None:
                self._remember_run(notice.run_key)

    def _remember_run(self, key: str) -> None:
        if self._alert_state is not None:
            self._alert_state = replace(self._alert_state, notified_run=key)
        self._runner(lambda: guarded(lambda: self._alerts.mark_run_notified(key)), _ignore)


def _ignore(_result: object) -> None:
    """Result of a write that nothing waits for."""
