"""Power and CPU readings (M6-T04): the CPU share math and the probe, with fake readers.

Only the live test touches Windows, and it only checks the value ranges, not the numbers.
"""

from __future__ import annotations

import sys
from typing import NoReturn

import pytest

from docsearch.platform.power import (
    AC_OFFLINE,
    CpuTimes,
    PowerProbe,
    cpu_percent_between,
    descendants_of,
)

AC_ONLINE = 1
AC_UNKNOWN = 255


def test_cpu_share_is_the_busy_part_of_the_elapsed_total() -> None:
    before = CpuTimes(idle=1000, total=2000)
    after = CpuTimes(idle=1400, total=3000)  # 1000 ticks elapsed, 400 idle, 600 busy
    assert cpu_percent_between(before, after) == pytest.approx(60.0)


def test_own_process_time_is_not_counted_as_other_work() -> None:
    before = CpuTimes(idle=0, total=1000)
    after = CpuTimes(idle=0, total=2000)  # 1000 ticks elapsed, all busy
    assert cpu_percent_between(before, after, own_busy=500) == pytest.approx(50.0)


def test_own_time_larger_than_the_busy_time_gives_zero_not_negative() -> None:
    before = CpuTimes(idle=0, total=0)
    after = CpuTimes(idle=500, total=1000)
    assert cpu_percent_between(before, after, own_busy=900) == 0.0


def test_no_elapsed_time_gives_zero() -> None:
    same = CpuTimes(idle=5, total=10)
    assert cpu_percent_between(same, same) == 0.0


def test_descendants_include_children_and_grandchildren_only() -> None:
    parents = {10: 1, 11: 10, 12: 11, 20: 1, 21: 2}
    assert descendants_of(10, parents) == frozenset({10, 11, 12})


def test_process_with_no_children_is_its_own_tree() -> None:
    assert descendants_of(7, {8: 1}) == frozenset({7})


def test_off_windows_the_probe_reports_on_ac_and_zero_cpu() -> None:
    def fail() -> NoReturn:
        raise AssertionError("no Windows call may be made off Windows")

    probe = PowerProbe(windows=False, read_ac_line=fail, read_machine=fail, read_own_busy=fail)
    assert probe.read().on_battery is False
    assert probe.read().cpu_percent == 0.0


class FakeMachine:
    """Scripted AC line, machine times and own-process busy time, changed by the test."""

    def __init__(self) -> None:
        self.ac = AC_ONLINE
        self.times = CpuTimes(idle=0, total=0)
        self.own = 0

    def read_ac(self) -> int:
        return self.ac

    def read_times(self) -> CpuTimes:
        return self.times

    def read_own(self) -> int:
        return self.own


def _probe(machine: FakeMachine) -> PowerProbe:
    return PowerProbe(
        windows=True,
        read_ac_line=machine.read_ac,
        read_machine=machine.read_times,
        read_own_busy=machine.read_own,
    )


@pytest.mark.parametrize(("ac", "on_battery"), [(AC_OFFLINE, True), (AC_ONLINE, False)])
def test_battery_follows_the_ac_line(ac: int, on_battery: bool) -> None:
    machine = FakeMachine()
    machine.ac = ac
    assert _probe(machine).read().on_battery is on_battery


def test_unknown_ac_line_is_not_treated_as_battery() -> None:
    machine = FakeMachine()
    machine.ac = AC_UNKNOWN
    assert _probe(machine).read().on_battery is False


def test_first_read_has_no_cpu_share_and_the_next_one_does() -> None:
    machine = FakeMachine()
    probe = _probe(machine)
    machine.times = CpuTimes(idle=0, total=1000)
    assert probe.read().cpu_percent == 0.0
    machine.times = CpuTimes(idle=100, total=2000)  # 900 of 1000 ticks busy
    assert probe.read().cpu_percent == pytest.approx(90.0)


def test_own_workers_busy_time_is_left_out_of_the_share() -> None:
    machine = FakeMachine()
    probe = _probe(machine)
    probe.read()
    machine.times = CpuTimes(idle=0, total=1000)
    machine.own = 800  # the app's own processes took 800 of the 1000 ticks
    assert probe.read().cpu_percent == pytest.approx(20.0)


@pytest.mark.skipif(sys.platform != "win32", reason="reads the real Windows power state")
def test_live_probe_on_windows_gives_values_in_range() -> None:
    probe = PowerProbe()
    probe.read()
    state = probe.read()
    assert isinstance(state.on_battery, bool)
    assert 0.0 <= state.cpu_percent <= 100.0
