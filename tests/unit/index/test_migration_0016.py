"""Migration 0016 (M15-T29): an index from version 15 keeps its records, answers and invoices, the
reads are cleared, and the next field pass writes the invoice flags of the PDF invoices.

Names, numbers and tax codes are invented. The fake reader gives the fields of one invoice for
every file it is given; no original is opened.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import DocumentType, FieldAnswer, FieldState, ReadField
from docsearch.fields.base import DocumentReaderRegistry, DocumentText
from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.field_pass import FieldPass
from docsearch.services.invoice_record_checks import RecordChecks
from tests.unit.index.field_support import full_contract, store
from tests.unit.index.invoice_list_support import invoice_record, pdf_file, pdf_invoice, xml_invoice
from tests.unit.services._field_seed import connect_to

BEFORE_0016: Final = 15
NOW: Final = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
TAX_FLAGS: Final = ("tax_code", "tax_code")  # seller and buyer codes of the synthetic invoice


class _InvoiceReader:
    """Claims every document and gives the fields of one invoice: total 1300 against 1000 + 100."""

    doc_type = DocumentType.INVOICE
    needs_words = False

    def __init__(self) -> None:
        record = invoice_record(total=Decimal("1300"), subtotal=Decimal("1000"), vat=Decimal("100"))
        self._fields: tuple[ReadField, ...] = tuple(item.read for item in record.fields)

    def recognise(self, doc: DocumentText) -> bool:
        return True

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        return self._fields


def _version_15_index(db_path: Path) -> tuple[int, int]:
    """An index of version 15 with a contract, an invoice read from a PDF, and an XML invoice.

    Returns the file ids of the contract and of the PDF invoice.
    """
    conn = connect(db_path)
    try:
        apply_migrations(conn, discover_migrations()[:BEFORE_0016])
        assert current_version(conn) == BEFORE_0016
        contract_file = pdf_file(conn, "contract.pdf", "hash-contract")
        store(conn, contract_file, "hash-contract", full_contract())
        with UnitOfWork(conn) as uow:
            uow.field_answers.put(
                "hash-contract",
                DocumentType.CONTRACT,
                ("title", 0),
                "Hợp đồng dịch vụ",
                FieldAnswer(FieldState.CONFIRMED, NOW),
            )
        invoice_file, _record = pdf_invoice(
            conn, "invoice.pdf", invoice_record(total=Decimal("1300"), subtotal=Decimal("1000"))
        )
        xml_invoice(conn, "invoice.xml", total="1100")
        conn.commit()
    finally:
        conn.close()
    return contract_file, invoice_file


def _pass(db_path: Path) -> None:
    FieldPass(
        connect_to(db_path),
        DocumentReaderRegistry((_InvoiceReader(),)),
        clock=lambda: NOW,
        checks=RecordChecks(today=NOW.date),
    ).run()


def _flags_of(db_path: Path, file_id: int) -> tuple[str, ...]:
    """The flags of the record of ``file_id`` (a record is replaced by each read, so by file)."""
    conn = open_migrated_index(db_path)
    try:
        stored = UnitOfWork(conn).fields.get_by_file(file_id)
        assert stored is not None
        return UnitOfWork(conn).record_flags.codes_of([stored.id]).get(stored.id, ())
    finally:
        conn.close()


def test_upgrade_keeps_records_answers_and_invoices_and_clears_the_reads(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    contract_file, _invoice_file = _version_15_index(db_path)

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == 16
        assert upgraded.execute("SELECT COUNT(*) FROM document_records").fetchone() == (2,)
        assert upgraded.execute("SELECT COUNT(*) FROM invoices").fetchone() == (1,)
        assert upgraded.execute("SELECT COUNT(*) FROM field_reads").fetchone() == (0,)
        assert upgraded.execute("SELECT COUNT(*) FROM invoice_record_flags").fetchone() == (0,)
        assert UnitOfWork(upgraded).fields.get_by_file(contract_file) is not None
        assert upgraded.execute("SELECT COUNT(*) FROM field_answers").fetchone() == (1,)
    finally:
        upgraded.close()


def _record_id(db_path: Path, file_id: int) -> int:
    conn = open_migrated_index(db_path)
    try:
        stored = UnitOfWork(conn).fields.get_by_file(file_id)
        assert stored is not None
        return stored.id
    finally:
        conn.close()


def test_the_first_pass_after_the_upgrade_writes_the_invoice_flags(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    _contract, invoice_file = _version_15_index(db_path)

    _pass(db_path)

    # The synthetic tax codes of the invoice fail the checksum: two tax code flags, then the total.
    assert _flags_of(db_path, invoice_file) == (*TAX_FLAGS, "total")


def test_an_answer_after_the_upgrade_removes_the_flag(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    _contract, invoice_file = _version_15_index(db_path)
    _pass(db_path)
    invoice_record_id = _record_id(db_path, invoice_file)
    answers = FieldAnswerService(
        connect_to(db_path),
        index_exists=lambda: True,
        now=lambda: NOW,
        checks=RecordChecks(today=NOW.date),
    )

    field = answers.correct(invoice_record_id, ("total", 0), "1100")

    assert field.state is FieldState.CORRECTED
    assert _flags_of(db_path, invoice_file) == TAX_FLAGS
