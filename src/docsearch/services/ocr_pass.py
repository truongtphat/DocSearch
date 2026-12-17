"""Pass 2 of indexing: OCR the scanned pages that pass 1 left behind (M3-T08, D-039, D-040).

``OcrPass.run`` runs after pass 1. For every file in ``ocr_pending`` it enqueues one job per
scanned page (priority = page count, so small files go first; pages with a text layer are
not queued), then runs the worker pool and stores each result as a page. When the pool has
drained, ``done`` jobs without a stored page are re-queued (bounded by the queue's attempts),
and each file with no jobs left becomes ``complete`` or ``failed``.

While OCR is not available (Tesseract or its language data missing, see ``ocr_ready``), no pool
is started and no page loses an attempt; once it is available again, the pages that failed only
for that reason are queued again (M13-T17, D-097).

Re-running is safe: enqueueing skips queued pages, so finished pages are not redone. In
``on-demand`` mode :meth:`OcrPass.run` does nothing; :meth:`OcrPass.ocr_files` does the same
work for the paths it is given. Pools, queues and the connection are injected.

Searchable copies (M3-T09, D-002): in ``index+copy`` mode, and for ``ocr_files(with_copy=True)``,
the pool also returns a one-page searchable PDF per page. Those are handed to a
:class:`PageCopySink` as they arrive, and the copy of each file that finishes is assembled
(complete or failed: the pages that were read are kept). Jobs of such a file are dropped first,
so every scanned page is OCR'd again and has its PDF.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.common.fs import to_os_path
from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileState, OcrMode
from docsearch.domain.models import FileRecord
from docsearch.extractors.base import ExtractorRegistry
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import FileRepository
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.jobs.queue import OcrJobQueue
from docsearch.jobs.worker_proc import OcrPageResult
from docsearch.jobs.workers import PoolProgress
from docsearch.ocr.base import OcrSettings, default_tessdata_dir, language_string
from docsearch.services.failures import failure_reason_for
from docsearch.services.indexing_pages import PageBuilder
from docsearch.services.ocr_grace import wait_for_in_flight
from docsearch.services.ocr_ready import Availability, prepare_ocr
from docsearch.services.ocr_results import OcrResultWriter, PageCopySink, assemble_copy_quietly
from docsearch.text.languages.base import LanguagePack

log = logging.getLogger("docsearch.ocr")

POLL_SECONDS = 0.2


class OcrPool(Protocol):
    """What pass 2 needs from a worker pool. ``OcrWorkerPool`` satisfies it."""

    def start(self) -> None:
        """Start the workers."""
        ...

    def poll_results(self) -> Iterator[OcrPageResult]:
        """Yield the results ready now; must be called until the queue drains."""
        ...

    def progress(self) -> PoolProgress:
        """Queue counts and the number of live workers."""
        ...

    def close(self) -> None:
        """Stop the workers and release resources."""
        ...


class OcrPassError(DocSearchError):
    """Pass 2 cannot run as configured."""


@dataclass(frozen=True, slots=True)
class OcrPassCounts:
    """What one pass 2 run did.

    Attributes:
        enqueued: Jobs added to the queue by this run.
        pages_stored: Results stored as pages (duplicates count once per copy).
        files_complete: Files that finished with every page read.
        files_failed: Files that finished with at least one page that could not be read.
    """

    enqueued: int = 0
    pages_stored: int = 0
    files_complete: int = 0
    files_failed: int = 0


class OcrPass:
    """Pass 2 of indexing. Each public call opens its own connection and closes it."""

    def __init__(
        self,
        settings: Settings,
        *,
        connect: Callable[[], IndexConnection],
        queue_factory: Callable[[IndexConnection], OcrJobQueue],
        pool_factory: Callable[[OcrSettings], OcrPool],
        packs: Sequence[LanguagePack],
        builder: PageBuilder,
        registry: ExtractorRegistry,
        clock: Callable[[], datetime],
        sleep: Callable[[float], None] = time.sleep,
        copies: PageCopySink | None = None,
        availability: Availability | None = None,
    ) -> None:
        self._settings = settings
        # The engine gets the configured DPI and the enabled languages (never a literal).
        self._ocr_settings = OcrSettings(
            languages=language_string(packs),
            dpi=settings.ocr_dpi,
            tessdata_dir=default_tessdata_dir(settings.tessdata_model),
        )
        self._connect = connect
        self._queue_factory = queue_factory
        self._pool_factory = pool_factory
        self._builder = builder
        self._registry = registry
        self._clock = clock
        self._sleep = sleep
        self._copies = copies
        self._availability = availability

    def run(self) -> OcrPassCounts:
        """OCR every ``ocr_pending`` file. Does nothing in ``on-demand`` mode.

        In ``index+copy`` mode the searchable copies of the files that finish are built.
        """
        mode = self._settings.ocr_mode
        if mode is OcrMode.ON_DEMAND:
            return OcrPassCounts()
        copy = mode is OcrMode.INDEX_AND_COPY and self._copies is not None
        conn = self._connect()
        try:
            unavailable = prepare_ocr(conn, self._ocr_settings, self._availability)
            return self._run_pending(conn, copy, unavailable)
        finally:
            conn.close()

    def ocr_files(self, paths: Sequence[Path], *, with_copy: bool = False) -> OcrPassCounts:
        """OCR the scanned pages of the indexed files at ``paths``, whatever the mode is.

        With ``with_copy`` every scanned page is OCR'd again (its jobs are dropped first) and
        the searchable copy of each file that finishes is built. Needs a copy sink.
        """
        if with_copy and self._copies is None:
            raise OcrPassError("searchable copies need a copy store")
        conn = self._connect()
        try:
            unavailable = prepare_ocr(conn, self._ocr_settings, self._availability)
            return self._run_paths(conn, paths, with_copy, unavailable)
        finally:
            conn.close()

    def _run_pending(
        self, conn: IndexConnection, copy: bool, unavailable: str | None
    ) -> OcrPassCounts:
        queue = self._queue_factory(conn)
        enqueued = 0
        for record in FileRepository(conn).iter_by_state(FileState.OCR_PENDING):
            enqueued += self._enqueue_file(conn, queue, record, fresh=False)
        return self._drain(conn, queue, enqueued, copy, unavailable)

    def _run_paths(
        self, conn: IndexConnection, paths: Sequence[Path], copy: bool, unavailable: str | None
    ) -> OcrPassCounts:
        queue = self._queue_factory(conn)
        files = FileRepository(conn)
        enqueued = 0
        for path in paths:
            record = files.get_by_path(path)
            if record is None:
                continue
            added = self._enqueue_file(conn, queue, record, fresh=copy)
            enqueued += added
            if queue.remaining(_id_of(record)) > 0 and record.state is not FileState.OCR_PENDING:
                _set_state(conn, record, FileState.OCR_PENDING)
        return self._drain(conn, queue, enqueued, copy, unavailable)

    def _enqueue_file(
        self, conn: IndexConnection, queue: OcrJobQueue, record: FileRecord, *, fresh: bool
    ) -> int:
        """Queue the scanned pages of one file; a failure is recorded, the file is kept.

        ``fresh`` drops the file's existing jobs first, so its pages are OCR'd again.
        """
        if not reachable(record.path):
            # Its root is away: no jobs, no failure. The file stays ocr_pending.
            log.info("OCR deferred: source not reachable")
            return 0
        try:
            if fresh:
                queue.discard_file(_id_of(record))
            return self._queue_scanned(queue, record)
        except Exception as exc:  # file boundary: the failure is recorded, never dropped
            _record_failure(
                conn, record, failure_reason_for(exc), type(exc).__name__, self._clock()
            )
            return 0

    def _queue_scanned(self, queue: OcrJobQueue, record: FileRecord) -> int:
        extractor = self._registry.resolve(record.path, record.kind)
        numbers = (unit.number for unit in extractor.iter_pages(record.path) if unit.needs_ocr)
        return queue.enqueue(_id_of(record), numbers, priority=record.page_count or 1)

    def _drain(
        self,
        conn: IndexConnection,
        queue: OcrJobQueue,
        enqueued: int,
        copy: bool,
        unavailable: str | None,
    ) -> OcrPassCounts:
        """Run the pool until no job is pending, then finish the files that are done.

        While OCR is ``unavailable`` no pool is started: the jobs stay pending, untouched.
        """
        copies = self._copies if copy else None
        writer = OcrResultWriter(conn, queue, self._builder, self._clock, copies)
        stored = 0
        if unavailable is None and _has_work(queue):
            if _is_paused(conn):
                log.info("OCR paused: %d pages left pending", queue.counts().pending)
            else:
                stored = self._run_pool(queue, writer, copy)
        complete, failed = self._finish(conn, queue, writer, copies)
        log.info(
            "OCR pass: %d queued, %d pages stored, %d files complete, %d failed",
            enqueued,
            stored,
            complete,
            failed,
        )
        return OcrPassCounts(enqueued, stored, complete, failed)

    def _run_pool(self, queue: OcrJobQueue, writer: OcrResultWriter, copy: bool) -> int:
        """Run the pool until the queue drains, then stop it; return the pages stored."""
        pool = self._pool_factory(replace(self._ocr_settings, want_pdf_page=copy))
        pool.start()
        try:
            return self._collect(pool, queue, writer)
        finally:
            pool.close()

    def _collect(self, pool: OcrPool, queue: OcrJobQueue, writer: OcrResultWriter) -> int:
        """Store results until the queue has no pending or running job; return pages stored."""
        stored = 0
        while True:
            got = _take_results(pool, writer)
            stored += got
            counts = queue.counts()
            if counts.pending + counts.running == 0:
                if pool.progress().workers_alive > 0:
                    stored += wait_for_in_flight(
                        lambda: _take_results(pool, writer), self._sleep, POLL_SECONDS
                    )
                if queue.reconcile_lost() == 0:
                    return stored + _take_results(pool, writer)
                continue
            if pool.progress().workers_alive == 0:
                log.warning("OCR pass stopped early: no worker is alive")
                return stored + _take_results(pool, writer)
            if got == 0:
                self._sleep(POLL_SECONDS)

    def _finish(
        self,
        conn: IndexConnection,
        queue: OcrJobQueue,
        writer: OcrResultWriter,
        copies: PageCopySink | None,
    ) -> tuple[int, int]:
        """Set each pending file with no jobs left to its end state; return (complete, failed)."""
        complete = failed = 0
        for record in FileRepository(conn).iter_by_state(FileState.OCR_PENDING):
            if not queue.has_jobs(_id_of(record)) or queue.remaining(_id_of(record)) > 0:
                continue
            if writer.finish_file(record) is FileState.FAILED:
                failed += 1
            else:
                complete += 1
            if copies is not None:
                assemble_copy_quietly(copies, record)
        return complete, failed


def _is_paused(conn: IndexConnection) -> bool:
    """True when the OCR control state is ``paused``: no worker is started, jobs stay pending."""
    return OcrControl(conn).get_state() is OcrRunState.PAUSED


def _has_work(queue: OcrJobQueue) -> bool:
    """True when jobs are pending or running, or a lost result has been re-queued."""
    requeued = queue.reconcile_lost()
    counts = queue.counts()
    return requeued > 0 or counts.pending + counts.running > 0


def _take_results(pool: OcrPool, writer: OcrResultWriter) -> int:
    """Store the results the pool has ready now; return how many were stored."""
    return sum(1 for result in pool.poll_results() if writer.store(result))


def reachable(path: Path) -> bool:
    """True when the file can be seen right now (its root is mounted and the file exists)."""
    return Path(to_os_path(path)).exists()


def _id_of(record: FileRecord) -> int:
    if record.id is None:
        raise OcrPassError("the file has no database id")
    return record.id


def _set_state(conn: IndexConnection, record: FileRecord, state: FileState) -> None:
    with UnitOfWork(conn) as uow:
        uow.files.update(replace(record, state=state))


def _record_failure(
    conn: IndexConnection,
    record: FileRecord,
    reason: FailureReason,
    detail: str,
    when: datetime,
) -> None:
    with UnitOfWork(conn) as uow:
        uow.failures.record(record.path, reason, when, detail=detail, file_id=record.id)
