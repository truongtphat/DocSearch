"""The indexer daemon: pass 1 and pass 2 in a loop, steered by the ``control`` table (M5-T01).

No Qt and no sockets. The desktop app starts this loop in a separate process
(``docsearch index --daemon``) and stops it by writing the control key ``daemon``. Progress comes
back through the same table: ``daemon_activity``, ``daemon_heartbeat`` and ``daemon_error``.
Only exception class names are stored, never messages or document text.

A heartbeat thread refreshes ``daemon_heartbeat`` every second, so a long pass does not look
dead. Each thread opens its own connection (SQLite connections are not shared across threads).
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import app_data_dir
from docsearch.config.settings import Settings
from docsearch.domain.enums import DaemonActivity, RunKind
from docsearch.domain.models import RunSummary
from docsearch.index.control import (
    ACTIVITY_KEY,
    DAEMON_KEY,
    HEARTBEAT_KEY,
    WAKE_KEY,
    read_control,
    write_control,
)
from docsearch.index.db import IndexConnection
from docsearch.jobs.autopause import AutoPauseRunner
from docsearch.platform.power import PowerProbe
from docsearch.scanning.watcher import FolderWatcher
from docsearch.services.container import Container, build_ocr_pass
from docsearch.services.copy_store import CopyStore
from docsearch.services.indexing import open_default_index, utc_now
from docsearch.services.metrics import build_metrics_sampler

log = logging.getLogger(__name__)

ERROR_KEY = "daemon_error"
RUN_VALUE = "run"
WAKE_VALUE = "1"
STOP_VALUE = "stop"
STOPPED_VALUE = "stopped"
HEARTBEAT_MAX_AGE = timedelta(seconds=15)
HEARTBEAT_SECONDS = 1.0
SLICE_SECONDS = 1.0


class DaemonState(StrEnum):
    """What the GUI shows about the indexer process."""

    RUNNING = "running"
    IDLE = "idle"
    STOPPED = "stopped"


@dataclass(frozen=True, slots=True)
class DaemonConfig:
    """Loop settings. ``idle_seconds`` is the sleep between passes when nothing changed."""

    idle_seconds: float = 30.0


class ScanStep(Protocol):
    """Pass 1: bring the index in line with the source folders (``IndexingService``)."""

    def run(
        self, kind: RunKind = RunKind.MANUAL, roots: Sequence[Path] | None = None
    ) -> RunSummary:
        """Index ``roots`` once."""
        ...


class OcrStep(Protocol):
    """Pass 2: OCR the pending pages (``OcrPass``)."""

    def run(self) -> object:
        """OCR every pending file once."""
        ...


class WatchSource(Protocol):
    """Folder watcher (M6-T02): reports the roots that had a quiet burst of changes."""

    def start(self) -> None:
        """Attach the watchers."""
        ...

    def stop(self) -> None:
        """Detach the watchers."""
        ...

    def take_due(self) -> frozenset[Path]:
        """Roots due for a targeted check. Each root is returned once per burst."""
        ...


class MetricsWatch(Protocol):
    """What the daemon needs from a metrics sampler (M10-T07)."""

    def start(self) -> None:
        """Start sampling."""
        ...

    def sample(self, event: str) -> None:
        """Log one reading now."""
        ...

    def stop(self) -> None:
        """Stop sampling."""
        ...


class PauseWatch(Protocol):
    """Auto-pause (M6-T04): pauses the OCR workers on battery or a busy CPU while running."""

    def start(self) -> None:
        """Start checking the power state."""
        ...

    def stop(self) -> None:
        """Stop checking and resume a pause it made."""
        ...


class IndexerDaemon:
    """Runs pass 1 then pass 2 in a loop until the control key ``daemon`` is ``stop``.

    Every pass that raises ``DocSearchError`` is logged by class name, recorded in
    ``daemon_error`` and skipped; the loop goes on. Other errors (for example a database that
    cannot be opened) end the loop, because the daemon cannot record anything without the index.

    With a ``watcher``, a change burst under a root ends the idle sleep early and runs one
    ``RunKind.WATCH`` pass on the touched roots only; then the daemon goes back to idling.
    """

    def __init__(
        self,
        indexing: ScanStep,
        ocr_pass: Callable[[], OcrStep],
        connect: Callable[[], IndexConnection],
        roots: Sequence[Path],
        *,
        sleep: Callable[[float], None] = time.sleep,
        config: DaemonConfig | None = None,
        first_kind: RunKind | None = RunKind.STARTUP,
        watcher: WatchSource | None = None,
        pauser: PauseWatch | None = None,
        metrics: MetricsWatch | None = None,
    ) -> None:
        self._indexing = indexing
        self._ocr_pass = ocr_pass
        self._connect = connect
        self._roots = tuple(roots)
        self._sleep = sleep
        self._config = DaemonConfig() if config is None else config
        self._first_kind = first_kind
        self._watcher = watcher
        self._pauser = pauser
        self._metrics = metrics

    def run(self) -> None:
        """Loop until a stop is requested, then write ``stopped`` to the control table.

        The key ``daemon`` is not reset here: a ``stop`` written before the start is honoured.
        The app clears it before it starts the process (see ``gui/indexer_process.py``).
        """
        log.info("indexer started: %d source folder(s)", len(self._roots))
        # Open once here so the schema exists before the heartbeat thread opens its own connection.
        self._connect().close()
        heartbeat = _Heartbeat(self._connect, HEARTBEAT_SECONDS)
        heartbeat.start()
        if self._watcher is not None:
            self._watcher.start()
        if self._pauser is not None:
            self._pauser.start()
        if self._metrics is not None:
            self._metrics.start()
        try:
            self._loop()
        finally:
            if self._metrics is not None:
                self._metrics.stop()
            if self._pauser is not None:
                self._pauser.stop()
            if self._watcher is not None:
                self._watcher.stop()
            heartbeat.stop()
        self._write(DAEMON_KEY, STOPPED_VALUE)
        log.info("indexer stopped")

    def run_once(self, kind: RunKind = RunKind.MANUAL) -> None:
        """One pass 1 then one pass 2. ``daemon_error`` keeps the cycle's last failure."""
        self._write(ERROR_KEY, "")
        self._step(
            DaemonActivity.SCANNING,
            lambda: self._indexing.run(kind, roots=self._roots),
        )
        self._step(DaemonActivity.READING, lambda: self._ocr_pass().run())
        if self._metrics is not None:
            self._metrics.sample("after-pass")

    def _loop(self) -> None:
        """The first pass uses ``first_kind`` (start-up check); later passes are MANUAL.

        With ``first_kind`` None the loop idles first and runs pass 2 once, with no scan.
        """
        if self._first_kind is None:
            self._idle()
            if not self._stop_requested():
                self._step(DaemonActivity.READING, lambda: self._ocr_pass().run())
        elif not self._stop_requested():
            self.run_once(self._first_kind)
            self._idle()
        while not self._stop_requested():
            self.run_once()
            self._idle()

    def _step(self, activity: DaemonActivity, action: Callable[[], object]) -> None:
        self._write(ACTIVITY_KEY, activity)
        try:
            action()
        except DocSearchError as exc:
            name = type(exc).__name__
            log.warning("indexer pass failed: %s: %s", name, exc, exc_info=True)
            self._write(ERROR_KEY, name)

    def _idle(self) -> None:
        """Sleep ``idle_seconds`` in one-second slices, leaving early on a stop or a wake request.

        A wake request ("Update now") is consumed here: the next pass starts at once.
        A watcher hit runs a targeted WATCH pass at once, then the idle sleep goes on.
        """
        self._write(ACTIVITY_KEY, DaemonActivity.IDLE)
        remaining = self._config.idle_seconds
        while remaining > 0 and not self._stop_requested() and not self._wake_requested():
            due = self._take_watch_hits()
            if due:
                self._watch_pass(due)
                self._write(ACTIVITY_KEY, DaemonActivity.IDLE)
                continue
            step = min(SLICE_SECONDS, remaining)
            self._sleep(step)
            remaining -= step
        if self._wake_requested():
            self._write(WAKE_KEY, "")

    def _take_watch_hits(self) -> frozenset[Path]:
        if self._watcher is None:
            return frozenset()
        return self._watcher.take_due()

    def _watch_pass(self, due: frozenset[Path]) -> None:
        self._step(
            DaemonActivity.SCANNING,
            lambda: self._indexing.run(RunKind.WATCH, roots=sorted(due)),
        )

    def _stop_requested(self) -> bool:
        return self._read(DAEMON_KEY) == STOP_VALUE

    def _wake_requested(self) -> bool:
        return self._read(WAKE_KEY) == WAKE_VALUE

    def _read(self, key: str) -> str | None:
        conn = self._connect()
        try:
            return read_control(conn, key)
        finally:
            conn.close()

    def _write(self, key: str, value: str) -> None:
        conn = self._connect()
        try:
            write_control(conn, key, value)
        finally:
            conn.close()


class _Heartbeat:
    """Writes ``daemon_heartbeat`` (UTC ISO time) every ``interval`` seconds from a thread."""

    def __init__(self, connect: Callable[[], IndexConnection], interval: float) -> None:
        self._connect = connect
        self._interval = interval
        self._halt = threading.Event()
        self._thread = threading.Thread(target=self._beat_loop, name="docsearch-heartbeat")

    def start(self) -> None:
        """Start beating; the first beat happens at once."""
        self._thread.daemon = True
        self._thread.start()

    def stop(self) -> None:
        """Stop beating and wait for the thread to end."""
        self._halt.set()
        self._thread.join(timeout=self._interval * 10)

    def _beat_loop(self) -> None:
        while True:
            try:
                self._beat()
            except DocSearchError as exc:
                log.warning("heartbeat write failed: %s", type(exc).__name__)
            if self._halt.wait(self._interval):
                return

    def _beat(self) -> None:
        conn = self._connect()
        try:
            write_control(conn, HEARTBEAT_KEY, utc_now().isoformat())
        finally:
            conn.close()


def request_stop(conn: IndexConnection) -> None:
    """Ask the running daemon to stop; it notices within one slice and writes ``stopped``."""
    write_control(conn, DAEMON_KEY, STOP_VALUE)


def request_wake(conn: IndexConnection) -> None:
    """Ask an idle daemon to start its next pass now ("Update now", M5-T07)."""
    write_control(conn, WAKE_KEY, WAKE_VALUE)


def clear_stop(conn: IndexConnection) -> None:
    """Forget an earlier stop request before a new daemon is started."""
    write_control(conn, DAEMON_KEY, RUN_VALUE)


def daemon_state(conn: IndexConnection, now: datetime | None = None) -> DaemonState:
    """RUNNING or IDLE while the heartbeat is fresh, otherwise STOPPED (treated as dead)."""
    moment = utc_now() if now is None else now
    value = read_control(conn, DAEMON_KEY)
    if value == STOPPED_VALUE or not _heartbeat_fresh(conn, moment):
        return DaemonState.STOPPED
    if value == STOP_VALUE:
        return DaemonState.RUNNING
    if read_control(conn, ACTIVITY_KEY) == DaemonActivity.IDLE:
        return DaemonState.IDLE
    return DaemonState.RUNNING


def _heartbeat_fresh(conn: IndexConnection, now: datetime) -> bool:
    raw = read_control(conn, HEARTBEAT_KEY)
    if raw is None:
        return False
    try:
        beat = datetime.fromisoformat(raw)
    except ValueError:
        return False
    if beat.tzinfo is None:
        return False
    return now - beat <= HEARTBEAT_MAX_AGE


def build_watcher(settings: Settings, roots: Sequence[Path]) -> WatchSource | None:
    """The folder watcher for ``roots`` when ``watch_folders`` is on; None switches it off."""
    if not settings.watch_folders:
        return None
    return FolderWatcher(roots)


def build_auto_pause(settings: Settings) -> AutoPauseRunner | None:
    """The auto-pause runner when ``auto_pause`` is on; None switches it off (M6-T04)."""
    if not settings.auto_pause:
        return None
    return AutoPauseRunner(
        open_default_index,
        PowerProbe().read,
        cpu_limit=float(settings.auto_pause_cpu_percent),
    )


def build_indexer_daemon(
    container: Container, roots: Sequence[Path], config: DaemonConfig | None = None
) -> IndexerDaemon:
    """The daemon wired to the real index, the container's indexing service and the OCR pass."""
    settings = container.settings
    store = CopyStore(app_data_dir)
    return IndexerDaemon(
        indexing=container.indexing,
        ocr_pass=lambda: build_ocr_pass(settings, store),
        connect=open_default_index,
        roots=roots,
        config=config,
        first_kind=RunKind.STARTUP if settings.startup_check else None,
        watcher=build_watcher(settings, roots),
        pauser=build_auto_pause(settings),
        metrics=build_metrics_sampler("indexer", include_children=True),
    )
