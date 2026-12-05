"""Auto-pause policy (M6-T04) with a fake power reading and clock, on a real control table."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.autopause import AutoPause
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.platform.power import PowerState

LIMIT = 70.0
INTERVAL = 10.0
AC = PowerState(on_battery=False, cpu_percent=10.0)
BATTERY = PowerState(on_battery=True, cpu_percent=5.0)
BUSY = PowerState(on_battery=False, cpu_percent=95.0)


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now


class FakePower:
    """The reading the policy gets next; counts how often it was asked."""

    def __init__(self, state: PowerState = AC) -> None:
        self.state = state
        self.reads = 0

    def __call__(self) -> PowerState:
        self.reads += 1
        return self.state


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[IndexConnection]:
    connection = open_migrated_index(tmp_path / "index.db")
    yield connection
    connection.close()


@pytest.fixture
def control(conn: IndexConnection) -> OcrControl:
    return OcrControl(conn)


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def power() -> FakePower:
    return FakePower()


@pytest.fixture
def policy(control: OcrControl, power: FakePower, clock: FakeClock) -> AutoPause:
    return AutoPause(control, power, cpu_limit=LIMIT, clock=clock, interval=INTERVAL)


def _sample(policy: AutoPause, clock: FakeClock, power: FakePower, state: PowerState) -> None:
    """Move the clock past the interval and take one sample of ``state``."""
    power.state = state
    clock.now += INTERVAL
    policy.tick()


def test_battery_pauses_after_two_samples_and_ac_resumes(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    _sample(policy, clock, power, BATTERY)
    assert control.get_state() is OcrRunState.RUN
    _sample(policy, clock, power, BATTERY)
    assert control.get_state() is OcrRunState.PAUSED
    assert policy.paused_by_us is True
    _sample(policy, clock, power, AC)
    assert control.get_state() is OcrRunState.RUN
    assert policy.paused_by_us is False


def test_a_user_pause_stays_when_the_conditions_clear(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    control.set_state(OcrRunState.PAUSED)
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, AC)
    _sample(policy, clock, power, AC)
    assert control.get_state() is OcrRunState.PAUSED
    assert policy.paused_by_us is False


def test_stopped_state_is_never_changed(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    control.set_state(OcrRunState.STOPPED)
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, BATTERY)
    assert control.get_state() is OcrRunState.STOPPED
    _sample(policy, clock, power, AC)
    assert control.get_state() is OcrRunState.STOPPED


def test_one_busy_spike_does_not_pause(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    _sample(policy, clock, power, BUSY)
    _sample(policy, clock, power, AC)
    _sample(policy, clock, power, BUSY)
    assert control.get_state() is OcrRunState.RUN


def test_cpu_over_the_limit_twice_pauses(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    _sample(policy, clock, power, BUSY)
    _sample(policy, clock, power, BUSY)
    assert control.get_state() is OcrRunState.PAUSED


def test_cpu_exactly_at_the_limit_counts_as_busy(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    at_limit = PowerState(on_battery=False, cpu_percent=LIMIT)
    _sample(policy, clock, power, at_limit)
    _sample(policy, clock, power, at_limit)
    assert control.get_state() is OcrRunState.PAUSED


def test_cpu_under_the_limit_never_pauses(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    for _ in range(5):
        _sample(policy, clock, power, PowerState(on_battery=False, cpu_percent=LIMIT - 1))
    assert control.get_state() is OcrRunState.RUN


def test_user_resume_during_an_auto_pause_is_respected(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, BATTERY)
    control.set_state(OcrRunState.RUN)  # the user resumes while still on battery
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, BATTERY)
    assert control.get_state() is OcrRunState.RUN
    assert policy.paused_by_us is False
    _sample(policy, clock, power, AC)  # the conditions clear once ...
    _sample(policy, clock, power, BATTERY)  # ... so a new run of busy samples may pause again
    _sample(policy, clock, power, BATTERY)
    assert control.get_state() is OcrRunState.PAUSED
    assert policy.paused_by_us is True


def test_no_reading_is_taken_before_the_interval_has_passed(
    policy: AutoPause, clock: FakeClock, power: FakePower
) -> None:
    policy.tick()
    assert power.reads == 1
    clock.now += INTERVAL - 1
    policy.tick()
    assert power.reads == 1
    clock.now += 1
    policy.tick()
    assert power.reads == 2


def test_release_resumes_a_pause_this_policy_made(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, BATTERY)
    policy.release()
    assert control.get_state() is OcrRunState.RUN


def test_release_keeps_a_pause_the_user_made(
    policy: AutoPause, control: OcrControl, clock: FakeClock, power: FakePower
) -> None:
    control.set_state(OcrRunState.PAUSED)
    _sample(policy, clock, power, BATTERY)
    _sample(policy, clock, power, BATTERY)
    policy.release()
    assert control.get_state() is OcrRunState.PAUSED
