"""Resource metrics lines in the log (M10-T07)."""

from __future__ import annotations

import sys

import pytest

from docsearch.platform.power import CpuTimes
from docsearch.platform.resources import (
    MachineMemory,
    ProcessMemory,
    ResourceProbe,
    ResourceReading,
    sum_memory,
)
from docsearch.services.metrics import MetricsSampler, metrics_line, share_percent

MB = 1024 * 1024


def _reading(busy: int, total: int, idle: int, rss_mb: int = 100) -> ResourceReading:
    return ResourceReading(
        processes=2,
        memory=ProcessMemory(working_set=rss_mb * MB, peak_working_set=300 * MB, private=80 * MB),
        busy=busy,
        machine=CpuTimes(idle=idle, total=total),
        machine_memory=MachineMemory(total=8000 * MB, available=3000 * MB, load_percent=62),
    )


def test_first_line_has_memory_but_no_cpu_share() -> None:
    line = metrics_line("indexer", "start", _reading(0, 1000, 500), None)

    assert line == (
        "metrics program=indexer event=start processes=2 rss_mb=100.0 peak_mb=300.0 "
        "private_mb=80.0 cpu_pct=na machine_cpu_pct=na machine_mem_pct=62 avail_mb=3000"
    )


def test_cpu_shares_come_from_the_time_between_two_readings() -> None:
    before = _reading(busy=0, total=1000, idle=600)
    after = _reading(busy=250, total=2000, idle=1100)

    line = metrics_line("indexer", "periodic", after, before)

    # Group: 250 of 1000 machine units = 25 %. Machine: 1 - 500/1000 idle = 50 %.
    assert "cpu_pct=25.0 machine_cpu_pct=50.0" in line


def test_share_is_zero_when_no_time_passed_and_capped_at_100() -> None:
    times = CpuTimes(idle=0, total=1000)
    assert share_percent(10, times, times) == 0.0
    assert share_percent(5000, times, CpuTimes(idle=0, total=2000)) == 100.0


def test_sampler_logs_start_periodic_and_stop_lines(caplog: pytest.LogCaptureFixture) -> None:
    readings = iter([_reading(i * 10, 1000 * (i + 1), 500 * (i + 1)) for i in range(50)])
    sampler = MetricsSampler("indexer", lambda: next(readings), interval=0.01)

    with caplog.at_level("INFO", logger="docsearch.metrics"):
        sampler.start()
        sampler.sample("after-pass")
        sampler.stop()

    events = [record.getMessage().split()[2] for record in caplog.records]
    assert events[0] == "event=start"
    assert "event=after-pass" in events
    assert events[-1] == "event=stop"


def test_sampler_logs_nothing_where_nothing_can_be_read(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level("INFO", logger="docsearch.metrics"):
        MetricsSampler("indexer", lambda: None).sample("start")

    assert caplog.records == []


def test_a_failed_read_is_a_warning_not_an_error(caplog: pytest.LogCaptureFixture) -> None:
    def fail() -> ResourceReading:
        raise OSError("denied")

    with caplog.at_level("INFO", logger="docsearch.metrics"):
        MetricsSampler("indexer", fail).sample("start")

    assert "metrics not read: OSError" in caplog.text


def test_probe_sums_the_process_and_its_children_only_when_asked() -> None:
    parents = {10: 1, 11: 10, 12: 11, 20: 1}
    memory = {pid: ProcessMemory(pid, pid, pid) for pid in parents}

    def probe(include_children: bool) -> ResourceReading | None:
        return ResourceProbe(
            include_children=include_children,
            windows=True,
            pid=10,
            read_parents=lambda: parents,
            read_memory=memory.__getitem__,
            read_busy=lambda pid: pid * 100,
            read_machine=lambda: CpuTimes(idle=0, total=1),
            read_machine_memory=lambda: MachineMemory(total=1, available=1, load_percent=1),
        ).read()

    tree = probe(True)
    alone = probe(False)

    assert tree is not None and alone is not None
    assert (tree.processes, tree.memory.working_set, tree.busy) == (3, 33, 3300)
    assert (alone.processes, alone.memory.working_set, alone.busy) == (1, 10, 1000)


def test_probe_reads_nothing_off_windows() -> None:
    assert ResourceProbe(include_children=True, windows=False).read() is None


def test_sum_memory_adds_every_field() -> None:
    total = sum_memory([ProcessMemory(1, 2, 3), ProcessMemory(10, 20, 30)])

    assert total == ProcessMemory(working_set=11, peak_working_set=22, private=33)


@pytest.mark.skipif(sys.platform != "win32", reason="needs Windows")
def test_real_probe_reads_this_process() -> None:
    reading = ResourceProbe(include_children=False).read()

    assert reading is not None
    assert reading.processes == 1
    assert reading.memory.working_set > 0
    assert reading.machine_memory.total > reading.machine_memory.available > 0
