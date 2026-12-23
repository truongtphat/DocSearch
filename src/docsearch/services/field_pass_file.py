"""One file of the field pass (M15-T07): read its stored text in one transaction.

The file's hash is compared with the hash the query saw, inside the same transaction as the
write, so a file that changed meanwhile is left for the next pass. Originals are never opened:
only the stored pages are read. A reader that raises any exception is recorded as ``failed``
with the exception's class name in snake case; ``MemoryError``, ``KeyboardInterrupt`` and
database errors are not caught here.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from datetime import datetime
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch.domain.document_lists import ReadOutcome, UnreadFile
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import FileRecord
from docsearch.fields.base import DocumentReaderRegistry, DocumentText, PageText
from docsearch.index.db import IndexConnection, IndexDatabaseError
from docsearch.index.field_pass_queries import first_pages
from docsearch.index.unit_of_work import UnitOfWork

log = logging.getLogger("docsearch.services.fields")

# The kinds a reader can look at; every other kind is noted as ``none`` without a reader.
READ_KINDS: Final = frozenset({FileKind.PDF, FileKind.DOCX, FileKind.DOC})
WORD_KINDS: Final = frozenset({FileKind.DOCX, FileKind.DOC})
_WORD_BOUNDARY: Final = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])")
_SCAN_CHECK_PAGES: Final = 2


def read_file(
    conn: IndexConnection,
    registry: DocumentReaderRegistry,
    pending: UnreadFile,
    *,
    limit: int,
    rules_version: int,
    now: datetime,
) -> ReadOutcome | None:
    """Read one file and store its record and note; None when its hash changed (skipped).

    At most ``limit`` pages are given to the readers, in page order. The file's own transaction
    holds the record, the note and the hash check.
    """
    with UnitOfWork(conn) as uow:
        record = uow.files.get_by_id(pending.file_id)
        if record is None or record.hash != pending.content_hash:
            return None
        pages = first_pages(conn, pending.file_id, limit) if record.kind in READ_KINDS else ()
        outcome, reason = _decide(uow, registry, record, pending.content_hash, pages)
        uow.fields.note_read(
            file_id=pending.file_id,
            content_hash=pending.content_hash,
            rules_version=rules_version,
            outcome=outcome,
            reason=reason,
            read_at=now,
        )
    return outcome


def _decide(
    uow: UnitOfWork,
    registry: DocumentReaderRegistry,
    record: FileRecord,
    content_hash: str,
    pages: Sequence[tuple[PageText, TextSource]],
) -> tuple[ReadOutcome, str | None]:
    """Decide the note of ``record``: its record is stored, removed, or not read at all."""
    file_id = _id_of(record)
    if record.kind not in READ_KINDS:
        uow.fields.delete_for_file(file_id)
        return ReadOutcome.NONE, None
    doc = DocumentText(source=_source(record.kind, pages), pages=tuple(page for page, _ in pages))
    try:
        found = registry.read_document(doc)
    except MemoryError:
        raise
    except Exception as exc:  # reader boundary: the failure is recorded, the pass goes on
        return _failed(uow, file_id, exc)
    if found is None:
        uow.fields.delete_for_file(file_id)
        return ReadOutcome.NONE, None
    try:
        uow.fields.replace_for_file(file_id, content_hash, found)
    except ValueError as exc:  # a value that does not fit its field; database errors go on up
        return _failed(uow, file_id, exc)
    return ReadOutcome.RECORD, None


def _failed(uow: UnitOfWork, file_id: int, exc: Exception) -> tuple[ReadOutcome, str]:
    """Note a failed read by class name only and drop the old record; never document text."""
    name = type(exc).__name__
    log.warning("field read failed: file %d, %s", file_id, name)
    uow.fields.delete_for_file(file_id)
    return ReadOutcome.FAILED, reason_code(name)


def _id_of(record: FileRecord) -> int:
    if record.id is None:
        raise IndexDatabaseError("the file has no database id")
    return record.id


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
