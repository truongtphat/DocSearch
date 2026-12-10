"""Resource metrics in the diagnostic log: memory and CPU of DocSearch over time (M10-T07).

A :class:`MetricsSampler` writes one ``metrics`` line every ``interval`` seconds from a
background thread, and on request (for example after an indexing pass). The line is
``key=value`` pairs so later analysis can parse it:

``metrics program=indexer event=periodic processes=3 rss_mb=212.4 peak_mb=380.0
private_mb=190.2 cpu_pct=12.5 machine_cpu_pct=41.0 machine_mem_pct=63 avail_mb=5821``

``cpu_pct`` is the group's share of the whole machine since the previous line (0-100).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from dataclasses import dataclass

from docsearch.platform.power import CpuTimes, cpu_percent_between
from docsearch.platform.resources import ResourceProbe, ResourceReading

log = logging.getLogger("docsearch.metrics")

DEFAULT_INTERVAL_SECONDS = 300.0
_MB = 1024 * 1024


def _mb(value: int) -> str:
    return f"{value / _MB:.1f}"


def share_percent(busy_delta: int, before: CpuTimes, after: CpuTimes) -> float:
    """``busy_delta`` as a percentage of the machine's CPU time between two readings."""
    total = after.total - before.total
    if total <= 0:
        return 0.0
    return round(min(100.0, max(0.0, 100.0 * busy_delta / total)), 1)


@dataclass(frozen=True, slots=True)
class ResourceFigures:
    """What a process group uses now, for display and for the log.

    ``cpu_percent`` and ``machine_cpu_percent`` are shares of the whole machine since the
    previous reading (0-100), or ``None`` on the first reading.
    """

    processes: int
    memory_bytes: int
    cpu_percent: float | None
    machine_memory_percent: int
    machine_cpu_percent: float | None


def resource_figures(now: ResourceReading, previous: ResourceReading | None) -> ResourceFigures:
    """Figures of ``now``; the CPU shares need ``previous``."""
    cpu = machine_cpu = None
    if previous is not None:
        cpu = share_percent(now.busy - previous.busy, previous.machine, now.machine)
        machine_cpu = round(cpu_percent_between(previous.machine, now.machine), 1)
    return ResourceFigures(
        processes=now.processes,
        memory_bytes=now.memory.working_set,
        cpu_percent=cpu,
        machine_memory_percent=now.machine_memory.load_percent,
        machine_cpu_percent=machine_cpu,
    )


class ResourceMonitor:
    """Reads the figures on request, keeping the last reading for the CPU shares."""

    def __init__(self, read: Callable[[], ResourceReading | None]) -> None:
        self._read = read
        self._previous: ResourceReading | None = None
        self._lock = threading.Lock()

    def read(self) -> ResourceFigures | None:
        """Figures now, or ``None`` where nothing can be read (not Windows, or a failed read)."""
        try:
            now = self._read()
        except OSError:
            return None
        if now is None:
            return None
        with self._lock:
            previous, self._previous = self._previous, now
        return resource_figures(now, previous)


def build_resource_monitor() -> ResourceMonitor:
    """A monitor of this process and its children: the desktop app, the indexer it started and
    the indexer's OCR workers, so the figure is what DocSearch uses in total."""
    return ResourceMonitor(ResourceProbe(include_children=True).read)


def metrics_line(
    program: str, event: str, now: ResourceReading, previous: ResourceReading | None
) -> str:
    """The ``key=value`` text of one reading; CPU figures need a previous reading."""
    figures = resource_figures(now, previous)
    cpu = "na" if figures.cpu_percent is None else str(figures.cpu_percent)
    machine_cpu = "na" if figures.machine_cpu_percent is None else str(figures.machine_cpu_percent)
    memory = now.memory
    machine = now.machine_memory
    return (
        f"metrics program={program} event={event} processes={now.processes} "
        f"rss_mb={_mb(memory.working_set)} peak_mb={_mb(memory.peak_working_set)} "
        f"private_mb={_mb(memory.private)} cpu_pct={cpu} machine_cpu_pct={machine_cpu} "
        f"machine_mem_pct={machine.load_percent} avail_mb={machine.available // _MB}"
    )


class MetricsSampler:
    """Logs a metrics line now and then. ``read`` gives ``None`` where nothing can be read."""

    def __init__(
        self,
        program: str,
        read: Callable[[], ResourceReading | None],
        *,
        interval: float = DEFAULT_INTERVAL_SECONDS,
    ) -> None:
        self._program = program
        self._read = read
        self._interval = interval
        self._previous: ResourceReading | None = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def sample(self, event: str) -> None:
        """Log one line now. A failed read is logged as a warning, never raised."""
        try:
            now = self._read()
        except OSError as exc:
            log.warning("metrics not read: %s", type(exc).__name__)
            return
        if now is None:
            return
        with self._lock:
            previous, self._previous = self._previous, now
        log.info(metrics_line(self._program, event, now, previous))

    def start(self) -> None:
        """Log a ``start`` line, then a ``periodic`` line every interval in a daemon thread."""
        self.sample("start")
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="metrics-sampler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        """End the thread and log a ``stop`` line."""
        thread = self._thread
        self._thread = None
        self._stop.set()
        if thread is not None:
            thread.join()
        self.sample("stop")

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            self.sample("periodic")


def build_metrics_sampler(program: str, *, include_children: bool) -> MetricsSampler:
    """A sampler reading this process (and its children when asked) every five minutes."""
    return MetricsSampler(program, ResourceProbe(include_children=include_children).read)
