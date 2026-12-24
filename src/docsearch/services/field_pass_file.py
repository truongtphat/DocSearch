"""One file of the field pass (M15-T07, M15-T27): read its stored text, then store the result.

A file is read in three steps. (1) Its row and first pages are read with no transaction open; a
hash that differs, or a PDF linked to an XML, skips it. (2) The readers run with no transaction
open, so word boxes can be rendered or OCR'd without holding the write lock. (3) In one
transaction the row is read again: a changed hash or a link made meanwhile writes nothing;
otherwise the record, or its removal, its invoice flags (M15-T29) and the note are stored.

Originals are never opened for writing: only the stored pages and the word source are read. A
reader that raises any exception is recorded as ``failed`` with the exception's class name in
snake case; ``FieldReadPostponed`` skips the file without a note, and ``MemoryError``,
``KeyboardInterrupt`` and database errors are not caught here.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final

from docsearch.domain.document_fields import DocumentRecord, RecordSource
from docsearch.domain.document_lists import ReadOutcome, UnreadFile
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import FileRecord
from docsearch.fields.base import DocumentReaderRegistry, DocumentText, PageText
from docsearch.index.db import IndexConnection, IndexDatabaseError
from docsearch.index.field_pass_queries import first_pages, pdf_is_linked
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_words import FieldReadPostponed, FieldWords
from docsearch.services.invoice_record_checks import RecordChecks, renew_flags

log = logging.getLogger("docsearch.services.fields")

# The kinds a reader can look at; every other kind is noted as ``none`` without a reader.
READ_KINDS: Final = frozenset({FileKind.PDF, FileKind.DOCX, FileKind.DOC})
WORD_KINDS: Final = frozenset({FileKind.DOCX, FileKind.DOC})
_WORD_BOUNDARY: Final = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_SCAN_CHECK_PAGES: Final = 2


@dataclass(frozen=True, slots=True)
class _Head:
    """The file row and its first pages, read before the readers run."""

    record: FileRecord
    pages: tuple[tuple[PageText, TextSource], ...]


@dataclass(frozen=True, slots=True)
class _Result:
    """What the readers gave: a record (or None), or the exception a reader raised."""

    record: DocumentRecord | None = None
    failure: Exception | None = None


def read_file(
    conn: IndexConnection,
    registry: DocumentReaderRegistry,
    pending: UnreadFile,
    *,
    limit: int,
    rules_version: int,
    now: datetime,
    words: FieldWords | None,
    should_stop: Callable[[], bool],
    checks: RecordChecks,
) -> ReadOutcome | None:
    """Read one file and store its record, its invoice flags and its note; None when skipped.

    At most ``limit`` pages are given to the readers, in page order. None means the hash changed,
    a PDF is linked to an XML, or the read was postponed (no note, the old record stays).
    """
    head = _head(conn, pending, limit)
    if head is None:
        return None
    try:
        result = _read(registry, head, words, should_stop)
    except FieldReadPostponed:
        return None
    return _store(conn, pending, result, rules_version, now, checks=checks)


def _head(conn: IndexConnection, pending: UnreadFile, limit: int) -> _Head | None:
    """The row and first pages of the file, or None when it changed or is linked to an XML."""
    record = UnitOfWork(conn).files.get_by_id(pending.file_id)
    if record is None or record.hash != pending.content_hash:
        return None
    if pdf_is_linked(conn, pending.file_id):
        return None
    pages = first_pages(conn, pending.file_id, limit) if record.kind in READ_KINDS else ()
    return _Head(record, pages)


def _read(
    registry: DocumentReaderRegistry,
    head: _Head,
    words: FieldWords | None,
    should_stop: Callable[[], bool],
) -> _Result:
    """Run the readers on the file (no transaction is open here). Reader errors are results."""
    record = head.record
    if record.kind not in READ_KINDS:
        return _Result()
    doc = DocumentText(
        source=_source(record.kind, head.pages), pages=tuple(page for page, _ in head.pages)
    )
    source = None
    if words is not None:
        sources = {page.number: text_source for page, text_source in head.pages}
        source = words.source_for(record, sources, should_stop)
    try:
        return _Result(registry.read_document(doc, source))
    except (MemoryError, FieldReadPostponed, IndexDatabaseError):
        raise
    except Exception as exc:  # reader boundary: the failure is recorded, the pass goes on
        return _Result(failure=exc)


def _store(
    conn: IndexConnection,
    pending: UnreadFile,
    result: _Result,
    rules_version: int,
    now: datetime,
    *,
    checks: RecordChecks,
) -> ReadOutcome | None:
    """Write the result in one transaction, unless the file changed or was linked meanwhile."""
    with UnitOfWork(conn) as uow:
        record = uow.files.get_by_id(pending.file_id)
        if record is None or record.hash != pending.content_hash:
            return None
        if pdf_is_linked(conn, pending.file_id):
            return None
        outcome, reason = _write(uow, pending, result, checks)
        uow.fields.note_read(
            file_id=pending.file_id,
            content_hash=pending.content_hash,
            rules_version=rules_version,
            outcome=outcome,
            reason=reason,
            read_at=now,
        )
    return outcome


def _write(
    uow: UnitOfWork, pending: UnreadFile, result: _Result, checks: RecordChecks
) -> tuple[ReadOutcome, str | None]:
    """Store the record of ``result`` with its invoice flags, remove the old one, or note the
    failure. The flags are written in the same transaction as the record."""
    file_id = pending.file_id
    if result.failure is not None:
        return _failed(uow, file_id, result.failure)
    if result.record is None:
        uow.fields.delete_for_file(file_id)
        return ReadOutcome.NONE, None
    try:
        record_id = uow.fields.replace_for_file(file_id, pending.content_hash, result.record)
        renew_flags(uow, record_id, checks)
    except ValueError as exc:  # a value that does not fit its field; database errors go on up
        return _failed(uow, file_id, exc)
    return ReadOutcome.RECORD, None


def _failed(uow: UnitOfWork, file_id: int, exc: Exception) -> tuple[ReadOutcome, str]:
    """Note a failed read by class name only and drop the old record; never document text."""
    name = type(exc).__name__
    log.warning("field read failed: file %d, %s", file_id, name)
    uow.fields.delete_for_file(file_id)
    return ReadOutcome.FAILED, reason_code(name)


def _source(kind: FileKind, pages: Sequence[tuple[PageText, TextSource]]) -> RecordSource:
    """Scan when one of the first pages came from OCR, else Word for Word files, else text."""
    if any(source is TextSource.OCR for _, source in pages[:_SCAN_CHECK_PAGES]):
        return RecordSource.SCAN
    if kind in WORD_KINDS:
        return RecordSource.WORD
    return RecordSource.TEXT


def reason_code(name: str) -> str:
    """The class name in snake case, e.g. ``FieldReaderError`` gives ``field_reader_error``."""
    return _WORD_BOUNDARY.sub("_", name).lower()
