"""Field pass: the third step after scanning and OCR (M15-T07).

It reads the fields of every finished file from the text already stored in the index, one file
per transaction. Only an invoice candidate is opened, read-only, for the word boxes of at most
three pages, by OCR for a scan (M15-T27, ``field_words``). It never makes a file
unsearchable. With no reader registered it returns at once and writes nothing.

``should_stop`` is asked before every file: the daemon's stop request, or OCR paused (by the
user or by auto-pause). A complete pass that was not stopped prunes the answers no file uses,
but only when no folder is offline and no folder removal is pending, so answers survive a
drive that is unplugged or a move still in progress.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from docsearch.domain.document_lists import ReadOutcome, UnreadFile
from docsearch.fields.base import RULES_VERSION, DocumentReaderRegistry
from docsearch.index.control import DAEMON_KEY, pending_removals, read_control
from docsearch.index.db import IndexConnection
from docsearch.index.field_pass_queries import offline_file_exists
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.services.daemon_state import STOP_VALUE
from docsearch.services.field_late_scans import relink_late_scans
from docsearch.services.field_pass_file import read_file
from docsearch.services.field_words import FieldWords
from docsearch.services.indexing import utc_now
from docsearch.services.invoice_links import InvoiceLinker
from docsearch.services.invoice_record_checks import RecordChecks

log = logging.getLogger("docsearch.services.fields")

MAX_PAGES: Final = 40  # pages of one document given to the readers
BATCH: Final = 100  # files asked for per query


@dataclass(frozen=True, slots=True)
class FieldPassCounts:
    """What one field pass did. Counts only, never names or values.

    Attributes:
        read: Files looked at (including those skipped because their hash changed).
        records: Files that got a record.
        failed: Files whose reader raised.
    """

    read: int = 0
    records: int = 0
    failed: int = 0


def _never() -> bool:
    return False


def stop_or_paused(connect: Callable[[], IndexConnection]) -> Callable[[], bool]:
    """The stop test of the field pass: the daemon's stop request, or OCR paused (M15-T07).

    OCR paused by the user or by auto-pause means the PC is left alone, so no file is read.
    """

    def should_stop() -> bool:
        conn = connect()
        try:
            return (
                read_control(conn, DAEMON_KEY) == STOP_VALUE
                or OcrControl(conn).get_state() is OcrRunState.PAUSED
            )
        finally:
            conn.close()

    return should_stop


class FieldPass:
    """The field step of the daemon and of ``docsearch index``. Each run opens its connection."""

    def __init__(
        self,
        connect: Callable[[], IndexConnection],
        readers: DocumentReaderRegistry,
        *,
        rules_version: int = RULES_VERSION,
        should_stop: Callable[[], bool] = _never,
        clock: Callable[[], datetime] = utc_now,
        words: FieldWords | None = None,
        links: InvoiceLinker | None = None,
        checks: RecordChecks | None = None,
    ) -> None:
        self._connect = connect
        self._readers = readers
        self._rules_version = rules_version
        self._should_stop = should_stop
        self._clock = clock
        self._words = words
        self._links = links
        self._checks = RecordChecks() if checks is None else checks

    @property
    def readers(self) -> DocumentReaderRegistry:
        """The registered readers (the status counts the files they wait for)."""
        return self._readers

    @property
    def enabled(self) -> bool:
        """True when at least one reader is registered; otherwise a run does nothing."""
        return bool(self._readers.doc_types())

    def run(self) -> FieldPassCounts:
        """Read every file that needs a read with the current rules, once per file."""
        if not self.enabled:
            return FieldPassCounts()
        conn = self._connect()
        try:
            return self._run(conn)
        finally:
            conn.close()

    def _run(self, conn: IndexConnection) -> FieldPassCounts:
        totals = _Tally()
        if self._links is not None:
            relink_late_scans(conn, self._links, self._rules_version, self._should_stop)
        after_id = 0
        stopped = False
        while not stopped:
            batch = UnitOfWork(conn).fields.unread(self._rules_version, BATCH, after_id)
            if not batch:
                break
            for pending in batch:
                if self._should_stop():
                    stopped = True
                    break
                after_id = pending.file_id
                totals.add(self._read_one(conn, pending))
        if not stopped and _may_prune(conn):
            _prune(conn)
        counts = totals.counts()
        log.info(
            "field pass: %d files read, %d records, %d failed",
            counts.read,
            counts.records,
            counts.failed,
        )
        return counts

    def _read_one(self, conn: IndexConnection, pending: UnreadFile) -> ReadOutcome | None:
        return read_file(
            conn,
            self._readers,
            pending,
            limit=MAX_PAGES,
            rules_version=self._rules_version,
            now=self._clock(),
            words=self._words,
            checks=self._checks,
            should_stop=self._should_stop,
        )


class _Tally:
    """Running counts of one pass; turned into ``FieldPassCounts`` at the end."""

    def __init__(self) -> None:
        self._read = 0
        self._records = 0
        self._failed = 0

    def add(self, outcome: ReadOutcome | None) -> None:
        """Count one file: ``None`` means it was skipped (looked at, not read)."""
        self._read += 1
        if outcome is ReadOutcome.RECORD:
            self._records += 1
        elif outcome is ReadOutcome.FAILED:
            self._failed += 1

    def counts(self) -> FieldPassCounts:
        return FieldPassCounts(self._read, self._records, self._failed)


def _may_prune(conn: IndexConnection) -> bool:
    """Prune only when every folder is online and no folder removal is still pending."""
    return not offline_file_exists(conn) and not pending_removals(conn)


def _prune(conn: IndexConnection) -> None:
    with UnitOfWork(conn) as uow:
        uow.field_answers.prune()
