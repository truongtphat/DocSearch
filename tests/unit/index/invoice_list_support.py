"""Synthetic helpers for the combined invoice list tests (M15-T28).

XML invoices and invoices read from PDFs are stored the way the indexer stores them. Every name,
number and tax code is invented; the tax codes fail the official checksum.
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
)
from docsearch.domain.document_lists import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.invoice import EInvoice, Party
from docsearch.domain.models import FileRecord
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import amount_read, date_read, store, text_read

TAX_A = "1111111111"
TAX_B = "3333333333"
TAX_C = "5555555555"
ANSWERED_AT = datetime(2026, 5, 3, 9, 0, tzinfo=UTC)
ROOT = Path("Synthetic")


def open_index(db: Path) -> sqlite3.Connection:
    """A migrated index at ``db``."""
    return open_migrated_index(db)


def xml_invoice(
    conn: sqlite3.Connection,
    name: str,
    *,
    serial: str = "C24TAA",
    number: str = "32",
    seller_tax: str | None = TAX_A,
    seller: str = "Seller Co",
    buyer: str = "Buyer Co",
    total: str = "100",
    day: date = date(2026, 1, 2),
    currency: str = "VND",
    pdf_file_id: int | None = None,
) -> int:
    """Store an e-invoice XML of ``name`` under the synthetic root; returns the invoice id."""
    total_value = Decimal(total)
    invoice = EInvoice(
        form="1",
        serial=serial,
        number=number,
        issue_date=day,
        currency=currency,
        seller=Party(seller, seller_tax),
        buyer=Party(buyer, TAX_B),
        lines=(),
        rate_summaries=(),
        subtotal=total_value - Decimal(10),
        vat_total=Decimal(10),
        discount_total=None,
        total=total_value,
        total_in_words=None,
    )
    with UnitOfWork(conn) as uow:
        root_id = uow.files.ensure_root(ROOT)
        record = uow.files.add(
            root_id,
            FileRecord(
                path=ROOT / name,
                size=1,
                mtime_ns=1,
                kind=FileKind.EINVOICE,
                state=FileState.COMPLETE,
            ),
        )
        if record.id is None:
            raise AssertionError("the file row has no id")
        invoice_id = uow.invoices.replace_for_file(record.id, invoice, ())
        if pdf_file_id is not None:
            conn.execute(
                "UPDATE invoices SET pdf_file_id = ?, pdf_link = 'stem' WHERE id = ?",
                (pdf_file_id, invoice_id),
            )
    return invoice_id


def pdf_file(conn: sqlite3.Connection, name: str, content_hash: str) -> int:
    """A PDF file row of the synthetic root with ``content_hash``; returns the file id."""
    with UnitOfWork(conn) as uow:
        root_id = uow.files.ensure_root(ROOT)
        record = uow.files.add(
            root_id,
            FileRecord(
                path=ROOT / name,
                size=1,
                mtime_ns=1,
                kind=FileKind.PDF,
                state=FileState.COMPLETE,
                hash=content_hash,
            ),
        )
    if record.id is None:
        raise AssertionError("the file row has no id")
    return record.id


def invoice_record(
    *,
    serial: str | None = "C24TAA",
    number: str | None = "32",
    seller_tax: str | None = TAX_A,
    seller: str | None = "Seller Co",
    buyer: str | None = "Buyer Co",
    total: Decimal | None = Decimal("100"),
    currency: str | None = "VND",
    day: date | None = date(2026, 1, 2),
    subtotal: Decimal | None = None,
    vat: Decimal | None = None,
    levels: dict[str, FieldLevel] | None = None,
    source: RecordSource = RecordSource.TEXT,
) -> DocumentRecord:
    """An invoice record read from a PDF. A missing value is left out; ``levels`` sets a level
    per field name (default sure)."""
    level_of = levels or {}

    def lv(name: str) -> FieldLevel:
        return level_of.get(name, FieldLevel.SURE)

    reads: list[ReadField] = []
    if serial is not None:
        reads.append(text_read(INVOICE_SERIAL, serial, level=lv(INVOICE_SERIAL)))
    if number is not None:
        reads.append(text_read(INVOICE_NUMBER, number, level=lv(INVOICE_NUMBER)))
    if seller_tax is not None:
        reads.append(text_read(SELLER_TAX_CODE, seller_tax, level=lv(SELLER_TAX_CODE)))
    if seller is not None:
        reads.append(text_read(SELLER_NAME, seller, level=lv(SELLER_NAME)))
    if buyer is not None:
        reads.append(text_read(BUYER_NAME, buyer, level=lv(BUYER_NAME)))
    reads.append(text_read(BUYER_TAX_CODE, TAX_B, level=lv(BUYER_TAX_CODE)))
    reads.append(text_read(INVOICE_FORM, "1", level=lv(INVOICE_FORM)))
    if day is not None:
        reads.append(date_read(ISSUE_DATE, day, level=lv(ISSUE_DATE)))
    if total is not None:
        reads.append(amount_read(TOTAL, total, level=lv(TOTAL)))
    if currency is not None:
        reads.append(text_read("currency", currency, level=lv("currency")))
    if subtotal is not None:
        reads.append(amount_read(SUBTOTAL, subtotal, level=lv(SUBTOTAL)))
    if vat is not None:
        reads.append(amount_read(VAT_TOTAL, vat, level=lv(VAT_TOTAL)))
    fields = tuple(DocumentField(read) for read in reads)
    return DocumentRecord(DocumentType.INVOICE, source, 1, fields)


def pdf_invoice(
    conn: sqlite3.Connection, name: str, record: DocumentRecord, *, content_hash: str | None = None
) -> tuple[int, int]:
    """Store a PDF invoice ``record`` of file ``name``; returns ``(file id, record id)``."""
    digest = content_hash or f"hash-{name}"
    file_id = pdf_file(conn, name, digest)
    record_id = store(conn, file_id, digest, record)
    return file_id, record_id


def answer_invoice(
    conn: sqlite3.Connection,
    content_hash: str,
    name: str,
    read_value: FieldValue,
    state: FieldState,
    *,
    value: FieldValue | None = None,
) -> None:
    """Answer one invoice field of the record with ``content_hash`` and refresh its list."""
    field_answer = FieldAnswer(state, ANSWERED_AT, value)
    with UnitOfWork(conn) as uow:
        uow.field_answers.put(
            content_hash, DocumentType.INVOICE, (name, 0), read_value, field_answer
        )
        uow.fields.refresh(content_hash)


def undo_invoice(conn: sqlite3.Connection, content_hash: str, name: str) -> None:
    """Remove the answer to one invoice field of ``content_hash`` and refresh its list."""
    with UnitOfWork(conn) as uow:
        uow.field_answers.remove(content_hash, DocumentType.INVOICE, (name, 0))
        uow.fields.refresh(content_hash)
