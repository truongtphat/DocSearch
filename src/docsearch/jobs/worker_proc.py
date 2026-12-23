"""OCR worker process side: the spawned entry point, engine loading and the page loop.

:func:`worker_main` runs in a spawned process. It lowers its priority, claims jobs from
``OcrJobQueue`` (fenced by ``attempts``), OCRs each page with an ``OcrEngine``, puts an
:class:`OcrPageResult` on the shared result queue and completes the job. A heartbeat thread
keeps the lease alive. When the parent is gone (``jobs/parent_watch.py``) the worker stops
claiming and exits. The parent side lives in ``jobs/workers.py``.

Spawned processes import this module again, so nothing here runs at import time and only
picklable values cross the process boundary.
"""

from __future__ import annotations

import importlib
import os
import threading
import time
from collections.abc import Callable, Iterable
from ctypes import c_double
from dataclasses import dataclass
from multiprocessing.queues import Queue as ResultQueue
from multiprocessing.sharedctypes import SynchronizedArray
from pathlib import Path
from typing import cast

from docsearch.common.errors import DocSearchError
from docsearch.domain.models import OcrJob
from docsearch.index.db import IndexConnection, connect
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.jobs.parent_watch import ParentWatch
from docsearch.jobs.queue import LeaseLostError, OcrJobQueue, SystemClock
from docsearch.ocr.base import OcrEngine, OcrEngineRegistry, OcrSettings
from docsearch.platform.priority import set_below_normal

PAUSE_POLL_SECONDS = 0.2
IDLE_POLL_SECONDS = 0.5
FILE_MISSING_CODE = "file-missing"
# Shared slot layout: busy-since (monotonic seconds, 0 when idle), file id, page, attempts.
SLOT_FIELDS = 4


class OcrPoolError(DocSearchError):
    """The worker pool is misconfigured or used in the wrong order."""


@dataclass(frozen=True)
class OcrPageResult:
    """The text of one OCR'd page, as handed from a worker to the parent.

    Attributes:
        file_id: Database id of the file.
        page: 1-based page number.
        worker: Name of the worker that OCR'd the page.
        text: Recognised text. Never logged.
        mean_confidence: Mean word confidence 0-100, or ``None``.
        pdf_page_bytes: One-page searchable PDF, or ``None`` when it was not requested (M3-T09).
    """

    file_id: int
    page: int
    worker: str
    text: str
    mean_confidence: float | None
    pdf_page_bytes: bytes | None = None


@dataclass(frozen=True)
class WorkerSpec:
    """Everything a spawned worker needs; all fields are picklable."""

    db_path: str
    engine_name: str
    engine_source: str
    settings: OcrSettings
    worker_id: str
    max_pages: int
    lease_seconds: int
    max_attempts: int


def load_engines(source: str) -> tuple[OcrEngine, ...]:
    """Call the ``module:function`` factory named by ``source`` and return its engines."""
    module_name, _, attr = source.partition(":")
    if not module_name or not attr:
        raise OcrPoolError("OCR engine source must look like 'module:function'")
    factory: Callable[[], Iterable[OcrEngine]] = getattr(importlib.import_module(module_name), attr)
    return tuple(factory())


def write_fields(slot: SynchronizedArray[c_double], fields: list[float]) -> None:
    """Store all slot fields under the slot's lock. The array holds doubles by design."""
    with slot.get_lock():
        for position, value in enumerate(fields):
            slot[position] = c_double(value)


def read_fields(slot: SynchronizedArray[c_double]) -> list[float]:
    """Read all slot fields under the slot's lock."""
    with slot.get_lock():
        return [cast("float", slot[position]) for position in range(SLOT_FIELDS)]


def _set_slot(slot: SynchronizedArray[c_double], job: OcrJob) -> None:
    write_fields(
        slot,
        [time.monotonic(), float(job.file_id), float(job.page), float(job.attempts)],
    )


def _clear_slot(slot: SynchronizedArray[c_double]) -> None:
    write_fields(slot, [0.0] * SLOT_FIELDS)


def fail_quietly(queue: OcrJobQueue, job: OcrJob, code: str) -> None:
    try:
        queue.fail(job, code)
    except LeaseLostError:
        # Fencing: the job was re-claimed or already timed out. Nothing to record here.
        return


def _heartbeat_loop(
    spec: WorkerSpec, job: OcrJob, lost: threading.Event, stop: threading.Event
) -> None:
    """Extend the job's lease every third of a lease until ``stop`` is set."""
    conn = connect(Path(spec.db_path))
    try:
        queue = _make_queue(conn, spec)
        interval = spec.lease_seconds / 3
        while not stop.wait(interval):
            try:
                queue.heartbeat(job)
            except LeaseLostError:
                lost.set()
                return
    finally:
        conn.close()


def _make_queue(conn: IndexConnection, spec: WorkerSpec) -> OcrJobQueue:
    return OcrJobQueue(
        conn,
        SystemClock(),
        lease_seconds=spec.lease_seconds,
        max_attempts=spec.max_attempts,
    )


@dataclass(frozen=True)
class _Tools:
    """What one page needs: the spec, the engine, the queues and the watch on the parent."""

    spec: WorkerSpec
    engine: OcrEngine
    queue: OcrJobQueue
    results: ResultQueue[OcrPageResult]
    parent: ParentWatch


def _ocr_one(tools: _Tools, job: OcrJob, lost: threading.Event) -> None:
    path = tools.queue.file_path(job.file_id)
    if path is None:
        fail_quietly(tools.queue, job, FILE_MISSING_CODE)
        return
    try:
        ocr = tools.engine.ocr_page(path, job.page, tools.spec.settings)
    except DocSearchError as exc:
        # Only the exception class name is stored: never its message, which may hold text.
        fail_quietly(tools.queue, job, type(exc).__name__)
        return
    if lost.is_set() or tools.parent.gone:
        # Nobody can take the result. The lease runs out and the page is read again.
        return
    tools.results.put(
        OcrPageResult(
            job.file_id,
            job.page,
            tools.spec.worker_id,
            ocr.text,
            ocr.mean_confidence,
            ocr.pdf_page_bytes,
        )
    )
    try:
        tools.queue.complete(job)
    except LeaseLostError:
        # The result is already queued; a re-claimed copy may also arrive. The consumer
        # must treat results as idempotent per (file_id, page).
        return


def _run_page(
    tools: _Tools,
    job: OcrJob,
    slot: SynchronizedArray[c_double],
) -> None:
    lost = threading.Event()
    stop_beat = threading.Event()
    beat = threading.Thread(
        target=_heartbeat_loop, args=(tools.spec, job, lost, stop_beat), daemon=True
    )
    _set_slot(slot, job)
    beat.start()
    try:
        _ocr_one(tools, job, lost)
    finally:
        stop_beat.set()
        beat.join()
        _clear_slot(slot)


def _work(
    spec: WorkerSpec,
    conn: IndexConnection,
    results: ResultQueue[OcrPageResult],
    slot: SynchronizedArray[c_double],
    parent: ParentWatch,
) -> None:
    registry = OcrEngineRegistry(load_engines(spec.engine_source))
    tools = _Tools(
        spec=spec,
        engine=registry.get(spec.engine_name),
        queue=_make_queue(conn, spec),
        results=results,
        parent=parent,
    )
    control = OcrControl(conn)
    pages = 0
    while pages < spec.max_pages and not parent.gone:
        state = control.get_state()
        if state is OcrRunState.STOPPED:
            return
        if state is OcrRunState.PAUSED:
            time.sleep(PAUSE_POLL_SECONDS)
            continue
        job = tools.queue.claim(spec.worker_id)
        if job is None:
            time.sleep(IDLE_POLL_SECONDS)
            continue
        _run_page(tools, job, slot)
        pages += 1


def worker_main(
    spec: WorkerSpec,
    results: ResultQueue[OcrPageResult],
    slot: SynchronizedArray[c_double],
) -> None:
    """Process entry point: lower priority, then claim and OCR pages until stopped or recycled."""
    parent = ParentWatch()
    parent.start()
    set_below_normal(os.getpid())
    conn = connect(Path(spec.db_path))
    try:
        _work(spec, conn, results, slot, parent)
    finally:
        conn.close()
