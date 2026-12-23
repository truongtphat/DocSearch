"""Synthetic helpers for the document field tests (M15-T06): files, reads, records, answers.

All names, numbers and tax codes are invented. The tax codes fail the official checksum.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    FieldLevel,
    FieldState,
    FieldValue,
    ReadField,
    RecordSource,
    TextSpan,
)
from docsearch.domain.preview import Highlight
from docsearch.index.codec import inserted_row_id
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork

T0 = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
T1 = datetime(2026, 5, 2, 9, 0, tzinfo=UTC)
TAX_A = "1111111111"
TAX_B = "3333333333"
HASH_A = "hash-a"
HASH_B = "hash-b"


def open_index(tmp_path: Path) -> sqlite3.Connection:
    """A migrated index in ``tmp_path``."""
    return open_migrated_index(tmp_path / "index.db")


def add_file(
    conn: sqlite3.Connection, path: str, content_hash: str | None, state: str = "complete"
) -> int:
    """Insert a file under a synthetic root and return its id."""
    conn.execute("INSERT OR IGNORE INTO roots (path) VALUES ('Synthetic')")
    root = conn.execute("SELECT id FROM roots WHERE path = 'Synthetic'").fetchone()
    cursor = conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, hash, kind, state) "
        "VALUES (?, ?, 1, 1, ?, 'pdf', ?)",
        (int(root[0]), path, content_hash, state),
    )
    return inserted_row_id(cursor)


def span(value: str) -> TextSpan:
    """A span covering the whole of ``value``."""
    return TextSpan(0, len(value))


def text_read(
    name: str,
    value: str,
    *,
    index: int = 0,
    level: FieldLevel = FieldLevel.SURE,
    reasons: tuple[str, ...] = (),
) -> ReadField:
    """A text field read from page 1 with a span."""
    return ReadField(name, value, value, 1, level, index, span(value), None, reasons)


def date_read(name: str, value: date, *, level: FieldLevel = FieldLevel.SURE) -> ReadField:
    """A date field read from page 1 with a span; the raw text is day/month/year."""
    raw = f"{value.day:02d}/{value.month:02d}/{value.year}"
    return ReadField(name, raw, value, 1, level, 0, span(raw), None, ())


def amount_read(name: str, value: Decimal, *, level: FieldLevel = FieldLevel.SURE) -> ReadField:
    """An amount field read from page 1 with a span."""
    raw = str(value)
    return ReadField(name, raw, value, 1, level, 0, span(raw), None, ())


def contract(*reads: ReadField, source: RecordSource = RecordSource.TEXT) -> DocumentRecord:
    """A contract record (rules version 1) of the given read fields."""
    return DocumentRecord(
        DocumentType.CONTRACT, source, 1, tuple(DocumentField(read) for read in reads)
    )


def full_contract(
    *,
    number: str = "HD-001",
    signing: date = date(2026, 3, 4),
    end: date | None = date(2027, 3, 4),
    value: Decimal | None = Decimal("150000000"),
    currency: str | None = "VND",
    title: str = "Hợp đồng dịch vụ",
    parties: tuple[tuple[str, str], ...] = (("Công ty Sao Mai", TAX_A),),
) -> DocumentRecord:
    """A contract with all list fields read sure; ``None`` values are left out."""
    reads: list[ReadField] = [text_read("title", title), text_read("contract_number", number)]
    reads.append(date_read("signing_date", signing))
    if end is not None:
        reads.append(date_read("end_date", end))
    if value is not None:
        reads.append(amount_read("contract_value", value))
    if currency is not None:
        reads.append(text_read("currency", currency))
    for index, (name, tax) in enumerate(parties):
        reads.append(text_read("party_name", name, index=index))
        reads.append(text_read("party_tax_code", tax, index=index))
    return contract(*reads)


def store(conn: sqlite3.Connection, file_id: int, content_hash: str, record: DocumentRecord) -> int:
    """Store ``record`` for ``file_id`` in one transaction; returns the record id."""
    with UnitOfWork(conn) as uow:
        return uow.fields.replace_for_file(file_id, content_hash, record)


def answer(
    conn: sqlite3.Connection,
    content_hash: str,
    key: tuple[str, int],
    read_value: FieldValue,
    state: FieldState,
    *,
    value: FieldValue | None = None,
    when: datetime = T0,
) -> None:
    """Store an answer to ``key`` and refresh the lists of ``content_hash``."""
    field_answer = FieldAnswer(state, when, value)
    with UnitOfWork(conn) as uow:
        uow.field_answers.put(content_hash, DocumentType.CONTRACT, key, read_value, field_answer)
        uow.fields.refresh(content_hash)


def row_count(conn: sqlite3.Connection, table: str) -> int:
    """Rows in ``table``."""
    row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
    return int(row[0])


def highlight() -> Highlight:
    """A synthetic box as fractions of the page."""
    return Highlight(0.1, 0.2, 0.5, 0.25)
