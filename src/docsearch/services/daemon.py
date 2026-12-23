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
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import app_data_dir
from docsearch.domain.enums import DaemonActivity, RunKind
from docsearch.index.control import (
    ACTIVITY_KEY,
    DAEMON_KEY,
    HEARTBEAT_KEY,
    WAKE_KEY,
)
from docsearch.index.db import IndexConnection
from docsearch.platform.instance_lock import InstanceLock
from docsearch.services.container import Container, build_ocr_pass
from docsearch.services.copy_store import CopyStore
from docsearch.services.daemon_control import ControlTable
from docsearch.services.daemon_parts import build_auto_pause, build_watcher
from docsearch.services.daemon_protocols import (
    FieldStep,
    MetricsWatch,
    OcrStep,
    PauseWatch,
    ScanStep,
    SingleInstance,
    WatchSource,
)
from docsearch.services.daemon_state import (
    ERROR_KEY,
    HEARTBEAT_MAX_AGE,
    HEARTBEAT_SECONDS,
    RUN_VALUE,
    STOP_VALUE,
    STOPPED_VALUE,
    WAKE_VALUE,
    DaemonState,
    Heartbeat,
    clear_stop,
    daemon_state,
    request_stop,
    request_wake,
)
from docsearch.services.indexing import open_default_index
from docsearch.services.metrics import build_metrics_sampler

# The names that moved to daemon_state, daemon_protocols and daemon_parts stay importable from here.
__all__ = [
    "ACTIVITY_KEY",
    "DAEMON_KEY",
    "ERROR_KEY",
    "HEARTBEAT_KEY",
    "HEARTBEAT_MAX_AGE",
    "HEARTBEAT_SECONDS",
    "RUN_VALUE",
    "STOPPED_VALUE",
    "STOP_VALUE",
    "WAKE_KEY",
    "WAKE_VALUE",
    "DaemonActivity",
    "DaemonConfig",
    "DaemonState",
    "FieldStep",
    "IndexerDaemon",
    "MetricsWatch",
    "OcrStep",
    "PauseWatch",
    "ScanStep",
    "SingleInstance",
    "WatchSource",
    "build_auto_pause",
    "build_indexer_daemon",
    "build_watcher",
    "clear_stop",
    "daemon_state",
    "request_stop",
    "request_wake",
]

log = logging.getLogger(__name__)

SLICE_SECONDS = 1.0
LOCK_NAME = "indexer.lock"
LOCK_WAIT_SECONDS = 5.0  # a stopped indexer may still be ending when the next one starts


@dataclass(frozen=True, slots=True)
class DaemonConfig:
    """Loop settings. ``idle_seconds`` is the sleep between passes when nothing changed."""

    idle_seconds: float = 30.0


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
        instance: SingleInstance | None = None,
        fields: FieldStep | None = None,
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
        self._instance = instance
        self._fields = fields
        self._control = ControlTable(connect)

    def run(self) -> None:
        """Loop until a stop is requested, then write ``stopped`` to the control table.

        The key ``daemon`` is not reset here: a ``stop`` written before the start is honoured.
        The app clears it before it starts the process (see ``gui/indexer_process.py``).
        When another daemon works on the index, this one returns and writes nothing.
        """
        if self._instance is None:
            self._run()
            return
        if not self._instance.acquire():
            log.info("another indexer is running already; this one ends")
            return
        try:
            self._run()
        finally:
            self._instance.release()

    def _run(self) -> None:
        log.info("indexer started: %d source folder(s)", len(self._roots))
        # Open once here so the schema exists before the heartbeat thread opens its own connection.
        self._connect().close()
        heartbeat = Heartbeat(self._connect, HEARTBEAT_SECONDS)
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
        self._control.write(DAEMON_KEY, STOPPED_VALUE)
        log.info("indexer stopped")

    def run_once(self, kind: RunKind = RunKind.MANUAL) -> None:
        """One pass 1 then one pass 2. ``daemon_error`` keeps the cycle's last failure."""
        self._control.write(ERROR_KEY, "")
        self._step(
            DaemonActivity.SCANNING,
            lambda: self._indexing.run(kind, roots=self._roots),
        )
        self._step(DaemonActivity.READING, lambda: self._ocr_pass().run())
        self._field_step()
        if self._metrics is not None:
            self._metrics.sample("after-pass")

    def _loop(self) -> None:
        """The first pass uses ``first_kind`` (start-up check); later passes are MANUAL.

        With ``first_kind`` None the loop idles first and runs pass 2 once, with no scan.
        """
        if self._first_kind is None:
            self._idle()
            if not self._control.stop_requested():
                self._step(DaemonActivity.READING, lambda: self._ocr_pass().run())
                self._field_step()
        elif not self._control.stop_requested():
            self.run_once(self._first_kind)
            self._idle()
        while not self._control.stop_requested():
            self.run_once()
            self._idle()

    def _step(self, activity: DaemonActivity, action: Callable[[], object]) -> None:
        self._control.write(ACTIVITY_KEY, activity)
        try:
            action()
        except DocSearchError as exc:
            name = type(exc).__name__
            log.warning("indexer pass failed: %s: %s", name, exc, exc_info=True)
            self._control.write(ERROR_KEY, name)

    def _idle(self) -> None:
        """Sleep ``idle_seconds`` in one-second slices, leaving early on a stop or a wake request.

        A wake request ("Update now") is consumed here: the next pass starts at once.
        A watcher hit runs a targeted WATCH pass at once, then the idle sleep goes on.
        """
        self._control.write(ACTIVITY_KEY, DaemonActivity.IDLE)
        remaining = self._config.idle_seconds
        while (
            remaining > 0
            and not self._control.stop_requested()
            and not self._control.wake_requested()
        ):
            due = self._take_watch_hits()
            if due:
                self._watch_pass(due)
                self._control.write(ACTIVITY_KEY, DaemonActivity.IDLE)
                continue
            step = min(SLICE_SECONDS, remaining)
            self._sleep(step)
            remaining -= step
        if self._control.wake_requested():
            self._control.write(WAKE_KEY, "")

    def _take_watch_hits(self) -> frozenset[Path]:
        if self._watcher is None:
            return frozenset()
        return self._watcher.take_due()

    def _watch_pass(self, due: frozenset[Path]) -> None:
        self._step(
            DaemonActivity.SCANNING,
            lambda: self._indexing.run(RunKind.WATCH, roots=sorted(due)),
        )
        self._field_step()

    def _field_step(self) -> None:
        """Pass 3: the fields of finished files. Without a reader it does nothing at all."""
        fields = self._fields
        if fields is None or not fields.enabled:
            return
        self._step(DaemonActivity.FIELDS, fields.run)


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
        instance=InstanceLock(app_data_dir() / LOCK_NAME, LOCK_WAIT_SECONDS),
        fields=container.fields,
    )
