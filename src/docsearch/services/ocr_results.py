"""Storing OCR results of pass 2 (M3-T08): one page per transaction, then the file's end state.

``OcrResultWriter.store`` upserts the page of one result, so a result that arrives twice (see
D-040, ``LeaseLostError``) leaves one row. A result whose job no longer exists (the file was
changed or removed meanwhile) is dropped. ``finish_file`` sets a file with no jobs left to
``complete``, or to ``failed`` with ``OCR_FAILED`` when some page ended failed; the pages that
were read stay searchable in both cases.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Protocol

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FailureReason, FileState, TextSource
from docsearch.domain.models import ExtractedPage, FileRecord, PageRecord
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.jobs.queue import OcrJobQueue
from docsearch.jobs.worker_proc import OcrPageResult
from docsearch.ocr.confidence import to_unit
from docsearch.services.indexing_pages import PageBuilder

log = logging.getLogger("docsearch.ocr")


class PageCopySink(Protocol):
    """Where pass 2 keeps searchable-copy material (M3-T09). ``CopyStore`` satisfies it."""

    def stage_page(self, file_id: int, page: int, pdf_bytes: bytes) -> None:
        """Keep the one-page searchable PDF of ``page`` until its file is assembled."""
        ...

    def assemble(self, record: FileRecord) -> None:
        """Build the searchable copy of the file from its staged pages. Raises on failure."""
        ...


def ocr_page_record(builder: PageBuilder, result: OcrPageResult) -> PageRecord:
    """The stored page for one OCR result: normalized text, finance tokens, confidence 0-1."""
    record = builder.build(
        ExtractedPage(number=result.page, text=result.text, source=TextSource.OCR)
    )
    if record is None:  # unreachable: the text of an OCR result is always a string
        raise ValueError("an OCR result must carry text")
    confidence = None if result.mean_confidence is None else to_unit(result.mean_confidence)
    return replace(record, ocr_confidence=confidence)


def assemble_copy_quietly(copies: PageCopySink, record: FileRecord) -> None:
    """Build the searchable copy of a finished file. A copy that cannot be built is logged.

    The file's end state stands: the copy is a product of pass 2, not part of the index.
    Only the exception class is logged, never its message (it may hold a path or text).
    """
    try:
        copies.assemble(record)
    except DocSearchError as exc:
        log.warning("searchable copy not built: %s", type(exc).__name__)


class OcrResultWriter:
    """Stores OCR results and file end states on one index connection."""

    def __init__(
        self,
        conn: IndexConnection,
        queue: OcrJobQueue,
        builder: PageBuilder,
        clock: Callable[[], datetime],
        copies: PageCopySink | None = None,
    ) -> None:
        self._conn = conn
        self._queue = queue
        self._builder = builder
        self._clock = clock
        self._copies = copies

    def store(self, result: OcrPageResult) -> bool:
        """Store one result as the page ``result.page`` of its file; False when it was dropped.

        The searchable PDF of the page, when the result carries one, is staged for the copy.
        """
        if not self._queue.is_queued(result.file_id, result.page):
            log.info("OCR result dropped: its job no longer exists")
            return False
        record = ocr_page_record(self._builder, result)
        with UnitOfWork(self._conn) as uow:
            uow.pages.upsert_page(result.file_id, record)
        if result.pdf_page_bytes is not None and self._copies is not None:
            self._copies.stage_page(result.file_id, result.page, result.pdf_page_bytes)
        return True

    def finish_file(self, record: FileRecord) -> FileState:
        """Set a file whose jobs are all done to ``complete`` or ``failed``; return the state."""
        if record.id is None:
            raise ValueError("the file has no database id")
        failed = self._queue.failed_count(record.id)
        state = FileState.FAILED if failed else FileState.COMPLETE
        with UnitOfWork(self._conn) as uow:
            uow.files.update(replace(record, state=state))
            if failed:
                uow.failures.record(
                    record.path,
                    FailureReason.OCR_FAILED,
                    self._clock(),
                    detail=f"{failed} page(s) could not be read",
                    file_id=record.id,
                )
            else:
                uow.failures.clear(record.path)
        return state
