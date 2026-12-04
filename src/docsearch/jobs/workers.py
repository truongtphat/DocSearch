"""OCR worker pool (parent side): start, pause, resume, stop, progress and results.

:class:`OcrWorkerPool` starts ``workers`` processes running ``worker_proc.worker_main``. It
watches each worker's current page for timeouts and replaces workers that exit (after
``max_pages``, after a kill, or after a crash). Workers never write ``pages``; the consumer
of :meth:`OcrWorkerPool.poll_results` does (M3-T08).
"""

from __future__ import annotations

import multiprocessing
import time
from collections.abc import Iterator
from ctypes import c_double
from dataclasses import dataclass
from multiprocessing.context import SpawnContext, SpawnProcess
from multiprocessing.queues import Queue as ResultQueue
from multiprocessing.sharedctypes import SynchronizedArray
from pathlib import Path
from queue import Empty
from types import TracebackType
from typing import Self

from docsearch.domain.models import OcrJob
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.jobs.worker_proc import (
    SLOT_FIELDS,
    OcrPageResult,
    OcrPoolError,
    WorkerSpec,
    fail_quietly,
    load_engines,
    read_fields,
    worker_main,
    write_fields,
)
from docsearch.ocr.base import OcrSettings

__all__ = [
    "DEFAULT_ENGINE_SOURCE",
    "OcrPageResult",
    "OcrPoolError",
    "OcrWorkerPool",
    "PoolProgress",
    "load_engines",
    "worker_main",
]

DEFAULT_WORKERS = 2
DEFAULT_MAX_PAGES = 200
DEFAULT_PAGE_TIMEOUT = 300.0
DEFAULT_LEASE_SECONDS = 120
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_ENGINE_SOURCE = "docsearch.ocr:builtin_engines"
MAX_CRASHES_IN_ROW = 3
JOIN_SECONDS = 5.0
SECONDS_PER_MINUTE = 60.0
TIMEOUT_CODE = "timeout"


@dataclass(frozen=True)
class PoolProgress:
    """A snapshot of the OCR queue and this pool's speed.

    Attributes:
        done: Jobs done in the queue (all runs).
        total_known: Jobs in any state in the queue.
        pages_per_minute: Pages this pool completed per minute since :meth:`OcrWorkerPool.start`.
        eta_seconds: Estimated seconds until pending and running jobs finish; ``None`` when
            the rate is still zero; ``0.0`` when nothing is left.
        workers_alive: Worker processes running now.
    """

    done: int
    total_known: int
    pages_per_minute: float
    eta_seconds: float | None
    workers_alive: int


@dataclass
class _Slot:
    """One worker position in the pool; its process is replaced when it exits."""

    index: int
    state: SynchronizedArray[c_double]
    generation: int = 0
    process: SpawnProcess | None = None
    crashes_in_row: int = 0
    killed_for_timeout: bool = False


class OcrWorkerPool:
    """Runs OCR worker processes over one index database. Use as a context manager.

    ``pause()`` stops new claims (running pages finish); ``resume()`` restarts them;
    ``stop()`` ends the workers. Results come out of :meth:`poll_results`.
    """

    def __init__(
        self,
        db_path: Path,
        engine_name: str,
        settings: OcrSettings,
        *,
        workers: int = DEFAULT_WORKERS,
        max_pages: int = DEFAULT_MAX_PAGES,
        page_timeout: float = DEFAULT_PAGE_TIMEOUT,
        lease_seconds: int = DEFAULT_LEASE_SECONDS,
        max_attempts: int = DEFAULT_MAX_ATTEMPTS,
        engine_source: str = DEFAULT_ENGINE_SOURCE,
    ) -> None:
        _check_pool_args(workers, max_pages, page_timeout)
        self._db_path = db_path
        self._engine_name = engine_name
        self._settings = settings
        self._worker_count = workers
        self._max_pages = max_pages
        self._page_timeout = page_timeout
        self._lease_seconds = lease_seconds
        self._max_attempts = max_attempts
        self._engine_source = engine_source
        self._ctx: SpawnContext = multiprocessing.get_context("spawn")
        self._results: ResultQueue[OcrPageResult] = self._ctx.Queue()
        self._slots: list[_Slot] = []
        self._conn: IndexConnection | None = None
        self._queue: OcrJobQueue | None = None
        self._control: OcrControl | None = None
        self._started_at = 0.0
        self._done_at_start = 0
        self._stopping = False

    def __enter__(self) -> Self:
        self.start()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def start(self) -> None:
        """Open the queue, make sure the run state is not ``stopped``, and start the workers.

        A ``paused`` state set before the run is kept: the workers then claim nothing until
        ``resume``. Any other stored state (or none) becomes ``run``.
        """
        if self._conn is not None:
            raise OcrPoolError("the OCR worker pool is already started")
        self._conn = open_migrated_index(self._db_path)
        self._queue = OcrJobQueue(
            self._conn,
            SystemClock(),
            lease_seconds=self._lease_seconds,
            max_attempts=self._max_attempts,
        )
        self._control = OcrControl(self._conn)
        if self._control.get_state() is not OcrRunState.PAUSED:
            self._control.set_state(OcrRunState.RUN)
        self._done_at_start = self._queue.counts().done
        self._started_at = time.monotonic()
        self._stopping = False
        self._slots = [
            _Slot(index, self._ctx.Array("d", SLOT_FIELDS, lock=True))
            for index in range(self._worker_count)
        ]
        for slot in self._slots:
            self._spawn(slot)

    def pause(self) -> None:
        """Stop new claims. Pages already running finish. Workers notice within about 0.2 s."""
        self._require_control().set_state(OcrRunState.PAUSED)

    def resume(self) -> None:
        """Let the workers claim jobs again."""
        self._require_control().set_state(OcrRunState.RUN)

    def stop(self, timeout: float = 30.0) -> None:
        """Ask the workers to exit, wait up to ``timeout`` seconds, then kill what is left."""
        if self._control is None:
            return
        self._stopping = True
        self._control.set_state(OcrRunState.STOPPED)
        deadline = time.monotonic() + timeout
        for slot in self._slots:
            process = slot.process
            if process is None:
                continue
            process.join(max(0.0, deadline - time.monotonic()))
            _kill_if_alive(process)
            slot.process = None

    def close(self) -> None:
        """Stop the workers and close the queue connection. Safe to call twice."""
        self.stop()
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            self._queue = None
            self._control = None

    def poll_results(self) -> Iterator[OcrPageResult]:
        """Replace exited workers, time out stuck pages, and yield the results ready now."""
        self._reap()
        while True:
            try:
                item = self._results.get_nowait()
            except Empty:
                return
            yield item

    def progress(self) -> PoolProgress:
        """Queue counts plus this pool's pages per minute and ETA."""
        queue = self._require_queue()
        counts = queue.counts()
        total = counts.pending + counts.running + counts.done + counts.failed
        remaining = counts.pending + counts.running
        elapsed = time.monotonic() - self._started_at
        done_here = counts.done - self._done_at_start
        per_second = done_here / elapsed if elapsed > 0 else 0.0
        if remaining == 0:
            eta: float | None = 0.0
        elif per_second > 0:
            eta = remaining / per_second
        else:
            eta = None
        return PoolProgress(
            done=counts.done,
            total_known=total,
            pages_per_minute=per_second * SECONDS_PER_MINUTE,
            eta_seconds=eta,
            workers_alive=self._live_count(),
        )

    def worker_pids(self) -> tuple[int, ...]:
        """Process ids of the live workers (for diagnostics and tests)."""
        return tuple(
            slot.process.pid
            for slot in self._slots
            if slot.process is not None and slot.process.is_alive() and slot.process.pid
        )

    def _live_count(self) -> int:
        """How many worker processes are running now."""
        return len(self.worker_pids())

    def _spawn(self, slot: _Slot) -> None:
        slot.generation += 1
        write_fields(slot.state, [0.0] * SLOT_FIELDS)
        spec = WorkerSpec(
            db_path=str(self._db_path),
            engine_name=self._engine_name,
            engine_source=self._engine_source,
            settings=self._settings,
            worker_id=f"w{slot.index}-{slot.generation}",
            max_pages=self._max_pages,
            lease_seconds=self._lease_seconds,
            max_attempts=self._max_attempts,
        )
        process = self._ctx.Process(
            target=worker_main,
            args=(spec, self._results, slot.state),
            name=spec.worker_id,
            daemon=True,
        )
        process.start()
        slot.process = process

    def _reap(self) -> None:
        for slot in self._slots:
            process = slot.process
            if process is None or self._stopping:
                continue
            if process.is_alive():
                self._check_timeout(slot, process)
            if not process.is_alive():
                self._on_exit(slot, process)

    def _check_timeout(self, slot: _Slot, process: SpawnProcess) -> None:
        busy_since, file_id, page, attempts = read_fields(slot.state)
        if busy_since <= 0.0 or time.monotonic() - busy_since <= self._page_timeout:
            return
        slot.killed_for_timeout = True
        _kill_if_alive(process)
        process.join(JOIN_SECONDS)
        job = OcrJob(file_id=int(file_id), page=int(page), attempts=int(attempts), priority=0)
        fail_quietly(self._require_queue(), job, TIMEOUT_CODE)

    def _on_exit(self, slot: _Slot, process: SpawnProcess) -> None:
        process.join(JOIN_SECONDS)
        slot.process = None
        crashed = not slot.killed_for_timeout and process.exitcode not in (0, None)
        slot.killed_for_timeout = False
        slot.crashes_in_row = slot.crashes_in_row + 1 if crashed else 0
        if slot.crashes_in_row >= MAX_CRASHES_IN_ROW:
            return
        self._spawn(slot)

    def _require_queue(self) -> OcrJobQueue:
        if self._queue is None:
            raise OcrPoolError("the OCR worker pool is not started")
        return self._queue

    def _require_control(self) -> OcrControl:
        if self._control is None:
            raise OcrPoolError("the OCR worker pool is not started")
        return self._control


def _check_pool_args(workers: int, max_pages: int, page_timeout: float) -> None:
    if workers < 1:
        raise OcrPoolError("workers must be at least 1")
    if max_pages < 1:
        raise OcrPoolError("max_pages must be at least 1")
    if page_timeout <= 0:
        raise OcrPoolError("page_timeout must be positive")


def _kill_if_alive(process: SpawnProcess) -> None:
    if process.is_alive():
        process.kill()
        process.join(JOIN_SECONDS)
