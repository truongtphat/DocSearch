"""Tray state, tooltip and notification rules (M5-T09). No Qt: fakes stand for the shell and index.

The catalog is the English one, so the words are checked. The key test is the quiet-by-default
one: a day of routine progress produces no notification at all.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import DaemonActivity, RunKind
from docsearch.domain.models import RunSummary
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.viewmodels.tray_vm import (
    TrayState,
    TrayViewModel,
    derive_state,
    tray_notices,
)
from docsearch.services.alerts import AlertState, run_key
from docsearch.services.daemon import DaemonState
from tests.gui.search_fakes import english_catalog, sync_runner

STARTED = datetime(2026, 12, 4, 22, 0, tzinfo=UTC)
PAGES = 1000


def finished_run(
    *, started: datetime = STARTED, new: int = 25, changed: int = 3, deleted: int = 2
) -> RunSummary:
    return RunSummary(
        kind=RunKind.NIGHTLY,
        started=started,
        finished=started + timedelta(hours=1),
        new=new,
        changed=changed,
        deleted=deleted,
        failed=1,
    )


def report(
    *,
    step: DaemonActivity | None = DaemonActivity.IDLE,
    done: int = 0,
    total: int | None = None,
    paused: bool = False,
    last_run: RunSummary | None = None,
    indexed: bool = True,
) -> StatusReport:
    if total is None:
        total = PAGES if done or paused else 0
    return StatusReport(
        indexed=indexed,
        ocr=OcrProgress(done=done, total=total, paused=paused),
        step=step,
        last_run=last_run,
    )


class FakeShell:
    """Stands for ``ShellViewModel``: holds a state and tells subscribers when it changes."""

    def __init__(self, state: ShellState) -> None:
        self._state = state
        self._subscribers: list[Callable[[ShellState], None]] = []

    @property
    def state(self) -> ShellState:
        return self._state

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        self._subscribers.append(callback)
        return lambda: self._subscribers.remove(callback)

    def set(self, status: StatusReport, daemon: DaemonState = DaemonState.RUNNING) -> None:
        self._state = ShellState(status=status, daemon=daemon)
        for callback in tuple(self._subscribers):
            callback(self._state)


@dataclass
class FakeAlerts:
    """Stands for ``AlertService``. ``fail`` makes the next reads raise, like a locked index."""

    alerts: AlertState = field(default_factory=AlertState)
    fail: bool = False
    seen_marks: int = 0
    notified: list[str] = field(default_factory=list)

    def read(self) -> AlertState:
        if self.fail:
            raise DocSearchError("index busy")
        return self.alerts

    def mark_problems_seen(self) -> None:
        self.seen_marks += 1
        self.alerts = AlertState(
            new_failures=0,
            daemon_error=self.alerts.daemon_error,
            notified_run=self.alerts.notified_run,
        )

    def mark_run_notified(self, key: str) -> None:
        self.notified.append(key)


class RecordingNotifier:
    def __init__(self) -> None:
        self.shown: list[tuple[str, str]] = []

    def notify(self, title: str, body: str) -> None:
        self.shown.append((title, body))


def make_vm(
    shell: FakeShell,
    alerts: FakeAlerts,
    notifier: RecordingNotifier,
    *,
    enabled: list[bool] | None = None,
) -> TrayViewModel:
    switch = [True] if enabled is None else enabled
    return TrayViewModel(
        shell=shell,
        alerts=alerts,
        notifier=notifier,
        notifications=lambda: switch[0],
        catalog=english_catalog(),
        runner=sync_runner,
    )


def started_vm(
    status: StatusReport | None = None,
    alerts: AlertState | None = None,
    *,
    enabled: list[bool] | None = None,
) -> tuple[TrayViewModel, FakeShell, FakeAlerts, RecordingNotifier]:
    shell = FakeShell(ShellState(status=status or report(), daemon=DaemonState.RUNNING))
    fake_alerts = FakeAlerts(alerts=alerts or AlertState())
    notifier = RecordingNotifier()
    vm = make_vm(shell, fake_alerts, notifier, enabled=enabled)
    vm.poll()
    return vm, shell, fake_alerts, notifier


# --- state derivation ------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("status", "daemon", "alerts", "expected"),
    [
        (report(), DaemonState.RUNNING, AlertState(), TrayState.IDLE),
        (
            report(step=DaemonActivity.SCANNING),
            DaemonState.RUNNING,
            AlertState(),
            TrayState.WORKING,
        ),
        (
            report(step=DaemonActivity.READING, done=5),
            DaemonState.RUNNING,
            AlertState(),
            TrayState.WORKING,
        ),
        (report(step=DaemonActivity.SCANNING), DaemonState.STOPPED, AlertState(), TrayState.IDLE),
        (
            report(done=2, paused=True, step=DaemonActivity.READING),
            DaemonState.RUNNING,
            AlertState(),
            TrayState.PAUSED,
        ),
        (report(done=10, total=10, paused=True), DaemonState.RUNNING, AlertState(), TrayState.IDLE),
        (
            report(step=DaemonActivity.SCANNING),
            DaemonState.RUNNING,
            AlertState(new_failures=2),
            TrayState.PROBLEM,
        ),
        (report(), DaemonState.RUNNING, AlertState(daemon_error=True), TrayState.PROBLEM),
        (
            report(done=2, paused=True),
            DaemonState.RUNNING,
            AlertState(new_failures=1),
            TrayState.PROBLEM,
        ),
    ],
)
def test_derive_state_for_each_situation(
    status: StatusReport, daemon: DaemonState, alerts: AlertState, expected: TrayState
) -> None:
    assert derive_state(status, daemon, alerts) is expected


def test_every_tray_state_is_reachable() -> None:
    reached = {
        derive_state(report(), DaemonState.RUNNING, AlertState()),
        derive_state(
            report(step=DaemonActivity.READING, done=1), DaemonState.RUNNING, AlertState()
        ),
        derive_state(report(done=1, paused=True), DaemonState.RUNNING, AlertState()),
        derive_state(report(), DaemonState.RUNNING, AlertState(new_failures=1)),
    }

    assert reached == set(TrayState)


# --- notification rules (pure) -----------------------------------------------------------------
def test_nothing_is_announced_without_a_previous_state() -> None:
    notices = tray_notices(
        None, TrayState.PROBLEM, report(last_run=finished_run()), AlertState(new_failures=3)
    )

    assert notices == ()


@pytest.mark.parametrize(
    ("previous", "state"),
    [
        (TrayState.IDLE, TrayState.WORKING),
        (TrayState.WORKING, TrayState.WORKING),
        (TrayState.WORKING, TrayState.PAUSED),
        (TrayState.PAUSED, TrayState.WORKING),
        (TrayState.PROBLEM, TrayState.IDLE),
    ],
)
def test_routine_changes_are_never_announced(previous: TrayState, state: TrayState) -> None:
    notices = tray_notices(previous, state, report(last_run=finished_run()), AlertState())

    assert notices == ()


def test_finished_run_is_announced_with_its_counts() -> None:
    run = finished_run(new=25, changed=3, deleted=2)

    notices = tray_notices(TrayState.WORKING, TrayState.IDLE, report(last_run=run), AlertState())

    assert len(notices) == 1
    notice = notices[0]
    assert notice.body_key == "notify.finished"
    assert notice.params == {"new": "25", "changed": "3", "deleted": "2"}
    assert notice.run_key == run_key(STARTED)


def test_a_run_already_announced_is_not_announced_again() -> None:
    run = finished_run()
    alerts = AlertState(notified_run=run_key(STARTED))

    notices = tray_notices(TrayState.WORKING, TrayState.IDLE, report(last_run=run), alerts)

    assert notices == ()


def test_a_run_still_in_progress_is_not_announced() -> None:
    unfinished = RunSummary(kind=RunKind.NIGHTLY, started=STARTED)

    notices = tray_notices(
        TrayState.WORKING, TrayState.IDLE, report(last_run=unfinished), AlertState()
    )

    assert notices == ()


def test_first_entry_into_problem_is_announced_with_the_count() -> None:
    notices = tray_notices(
        TrayState.IDLE, TrayState.PROBLEM, report(), AlertState(new_failures=1234)
    )

    assert [(n.body_key, n.params) for n in notices] == [("notify.problems", {"count": "1,234"})]


def test_staying_in_problem_is_silent() -> None:
    notices = tray_notices(
        TrayState.PROBLEM, TrayState.PROBLEM, report(), AlertState(new_failures=4)
    )

    assert notices == ()


def test_a_daemon_error_entering_problem_has_its_own_plain_wording() -> None:
    notices = tray_notices(
        TrayState.IDLE, TrayState.PROBLEM, report(), AlertState(daemon_error=True)
    )

    assert [n.body_key for n in notices] == ["notify.daemon_error"]


# --- the view model ----------------------------------------------------------------------------
def test_quiet_by_default_a_day_of_progress_updates_gives_no_notification() -> None:
    vm, shell, alerts, notifier = started_vm(
        report(step=DaemonActivity.SCANNING, last_run=RunSummary(RunKind.NIGHTLY, STARTED))
    )
    seen_states: set[TrayState] = set()
    # A day of routine work: a scan, then OCR pages go by one at a time, with pauses.
    for page in range(PAGES):
        paused = page % 250 == 249
        shell.set(
            report(
                step=DaemonActivity.READING,
                done=page,
                paused=paused,
                last_run=RunSummary(RunKind.NIGHTLY, STARTED),
            )
        )
        seen_states.add(vm.state)
    shell.set(report(step=DaemonActivity.SCANNING, last_run=RunSummary(RunKind.NIGHTLY, STARTED)))
    seen_states.add(vm.state)

    assert {TrayState.WORKING, TrayState.PAUSED} <= seen_states
    assert notifier.shown == []
    assert alerts.notified == []


def test_a_finished_run_is_announced_once_with_the_title_of_the_app() -> None:
    vm, shell, alerts, notifier = started_vm(report(step=DaemonActivity.SCANNING))

    shell.set(report(step=DaemonActivity.READING, done=3))
    shell.set(report(step=DaemonActivity.IDLE, last_run=finished_run()))
    shell.set(report(step=DaemonActivity.IDLE, last_run=finished_run()))
    vm.poll()

    assert notifier.shown == [("DocSearch", "Update finished: 25 new, 3 changed, 2 deleted")]
    assert alerts.notified == [run_key(STARTED)]


def test_turning_notifications_off_silences_a_finished_run() -> None:
    switch = [False]
    _vm, shell, alerts, notifier = started_vm(report(step=DaemonActivity.SCANNING), enabled=switch)

    shell.set(report(step=DaemonActivity.IDLE, last_run=finished_run()))

    assert notifier.shown == []
    assert alerts.notified == []


def test_a_new_run_is_announced_even_after_an_earlier_one() -> None:
    _vm, shell, alerts, notifier = started_vm(report(step=DaemonActivity.SCANNING))
    first = finished_run(started=STARTED, new=1)
    second = finished_run(started=STARTED + timedelta(days=1), new=7)

    shell.set(report(step=DaemonActivity.IDLE, last_run=first))
    shell.set(report(step=DaemonActivity.SCANNING, last_run=first))
    shell.set(report(step=DaemonActivity.IDLE, last_run=second))

    assert [body for _title, body in notifier.shown] == [
        "Update finished: 1 new, 3 changed, 2 deleted",
        "Update finished: 7 new, 3 changed, 2 deleted",
    ]
    assert alerts.notified == [run_key(STARTED), run_key(STARTED + timedelta(days=1))]


def test_problem_is_announced_once_while_it_lasts() -> None:
    vm, shell, alerts, notifier = started_vm()

    alerts.alerts = AlertState(new_failures=3)
    vm.poll()
    shell.set(report(step=DaemonActivity.SCANNING))
    shell.set(report(step=DaemonActivity.IDLE))
    vm.poll()

    assert vm.state is TrayState.PROBLEM
    assert notifier.shown == [
        ("DocSearch", "3 files could not be read. Open the problem list to see why.")
    ]


def test_opening_the_problem_list_clears_the_problem_and_a_new_one_is_announced_again() -> None:
    vm, _shell, alerts, notifier = started_vm(alerts=AlertState(new_failures=2))
    assert vm.state is TrayState.PROBLEM

    vm.mark_problems_seen()
    assert alerts.seen_marks == 1
    assert vm.state is TrayState.IDLE

    alerts.alerts = AlertState(new_failures=1)
    vm.poll()

    assert vm.state is TrayState.PROBLEM
    assert [body for _title, body in notifier.shown] == [
        "1 file could not be read. Open the problem list to see why."
    ]


def test_problems_that_exist_at_start_are_not_announced() -> None:
    vm, shell, _alerts, notifier = started_vm(alerts=AlertState(new_failures=5))
    shell.set(report(step=DaemonActivity.SCANNING))
    shell.set(report(step=DaemonActivity.IDLE, last_run=finished_run()))

    assert vm.state is TrayState.PROBLEM
    assert notifier.shown == []


def test_state_stays_idle_and_silent_until_the_alerts_are_read() -> None:
    shell = FakeShell(ShellState(status=report(), daemon=DaemonState.RUNNING))
    alerts = FakeAlerts(fail=True)
    notifier = RecordingNotifier()
    vm = make_vm(shell, alerts, notifier)

    vm.poll()
    shell.set(report(step=DaemonActivity.SCANNING))
    shell.set(report(step=DaemonActivity.IDLE, last_run=finished_run()))

    assert vm.state is TrayState.IDLE
    assert notifier.shown == []


def test_a_failed_read_is_survived_and_the_next_read_works() -> None:
    shell = FakeShell(ShellState(status=report(), daemon=DaemonState.RUNNING))
    alerts = FakeAlerts(fail=True)
    notifier = RecordingNotifier()
    vm = make_vm(shell, alerts, notifier)
    vm.poll()

    alerts.fail = False
    alerts.alerts = AlertState(daemon_error=True)
    vm.poll()

    assert vm.state is TrayState.PROBLEM


def test_tooltip_is_the_status_bar_sentence() -> None:
    vm, _shell, _alerts, _notifier = started_vm(report(indexed=False))

    assert vm.tooltip == english_catalog().t("status.first_index")


def test_tooltip_follows_the_state_of_the_index() -> None:
    vm, shell, _alerts, _notifier = started_vm(report(step=DaemonActivity.SCANNING))

    assert vm.tooltip == english_catalog().t("status.scanning")
    shell.set(report())
    assert vm.tooltip == english_catalog().t("status.idle")


def test_subscribers_hear_about_every_recomputation_and_none_after_dispose() -> None:
    vm, shell, _alerts, _notifier = started_vm()
    heard: list[int] = []
    vm.subscribe(lambda: heard.append(1))

    shell.set(report(step=DaemonActivity.SCANNING))
    assert heard == [1]

    vm.dispose()
    shell.set(report(step=DaemonActivity.IDLE))
    assert heard == [1]
    assert vm.state is TrayState.WORKING
