"""The side row of an invoice read from a PDF (M15-T28): settled rules, keys, parties, copy key.

The rows are built from hand-made records (invented names, numbers and tax codes that fail the
checksum). Contract rows must not change: their list columns, parties and copy key are checked
here as well.
"""

from __future__ import annotations

import re
import sqlite3
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    FieldLevel,
    FieldState,
)
from docsearch.domain.document_lists import LIST_FIELDS
from docsearch.index.field_rows import columns_of
from docsearch.index.migrate import open_migrated_index
from docsearch.index.pdf_invoice_rows import (
    InvoiceSide,
    invoice_copy_key,
    invoice_party_rows,
    invoice_side,
    sync_side,
)
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import full_contract, store
from tests.unit.index.invoice_list_support import (
    TAX_A,
    TAX_B,
    TAX_C,
    invoice_record,
    pdf_file,
)

HEX_DIGEST: Final = re.compile(r"[0-9a-f]{64}")
ANSWERED: Final = datetime(2026, 5, 3, tzinfo=UTC)


def _fold(text: str) -> str:
    return text.casefold()


def _side_of(record: DocumentRecord) -> InvoiceSide:
    columns = columns_of(record, LIST_FIELDS[DocumentType.INVOICE])
    return invoice_side(record, columns, _fold)


def test_a_fully_read_invoice_is_settled_with_normalised_keys() -> None:
    side = _side_of(
        invoice_record(serial="c24 taa", number="000032", subtotal=Decimal(90), vat=Decimal(10))
    )
    assert side.settled is True
    assert side.seller_tax_settled is True
    assert side.serial_key == "C24TAA"
    assert side.number_key == "32"
    assert side.seller_tax_key == TAX_A
    assert side.subtotal == Decimal(90)


def test_a_serial_read_to_check_is_not_settled() -> None:
    side = _side_of(invoice_record(levels={"invoice_serial": FieldLevel.CHECK}))
    assert side.settled is False
    assert side.serial_key == "C24TAA"


def test_a_misread_seller_code_stays_present_but_is_not_settled() -> None:
    side = _side_of(invoice_record(levels={"seller_tax_code": FieldLevel.CHECK}))
    assert side.seller_tax_key == TAX_A
    assert side.seller_tax_settled is False
    assert side.settled is True


def test_a_missing_seller_code_is_not_settled() -> None:
    side = _side_of(invoice_record(seller_tax=None))
    assert side.seller_tax_key is None
    assert side.settled is False


def test_a_subtotal_to_check_makes_the_row_unsettled() -> None:
    side = _side_of(invoice_record(subtotal=Decimal(90), levels={"subtotal": FieldLevel.CHECK}))
    assert side.settled is False


def test_a_total_without_currency_is_not_settled() -> None:
    side = _side_of(invoice_record(currency=None))
    assert side.settled is False


def test_a_missing_number_or_serial_gives_no_key() -> None:
    side = _side_of(invoice_record(number=None, serial=None))
    assert side.number_key is None
    assert side.serial_key is None
    assert side.settled is False


def test_copy_key_needs_serial_number_and_seller_code_and_ignores_the_total() -> None:
    record_a = invoice_record(total=Decimal(100))
    record_b = invoice_record(total=Decimal(999))
    key_a = invoice_copy_key(_side_of(record_a))
    key_b = invoice_copy_key(_side_of(record_b))
    assert key_a is not None and HEX_DIGEST.fullmatch(key_a)
    assert key_a == key_b

    other_serial = invoice_record(serial="C24TAB")
    other = invoice_copy_key(_side_of(other_serial))
    assert other != key_a

    no_code = invoice_record(seller_tax=None)
    assert invoice_copy_key(_side_of(no_code)) is None


def test_parties_are_seller_at_zero_and_buyer_at_one_and_a_missing_one_has_no_row() -> None:
    rows = invoice_party_rows(_side_of(invoice_record()))
    assert [row.position for row in rows] == [0, 1]
    assert rows[0].name_key == "seller co"
    assert rows[0].tax_key == TAX_A
    assert rows[1].tax_key == TAX_B

    no_seller = invoice_record(seller=None, seller_tax=None)
    assert [row.position for row in invoice_party_rows(_side_of(no_seller))] == [1]


def test_sync_side_writes_only_a_change(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        record = invoice_record()
        file_id = pdf_file(conn, "a.pdf", "hash-a")
        record_id = store(conn, file_id, "hash-a", record)
        assert sync_side(conn, record_id, _side_of(record)) is False
        changed = invoice_record(serial="C24TAB")
        assert sync_side(conn, record_id, _side_of(changed)) is True
        row = conn.execute(
            "SELECT serial_key FROM invoice_records WHERE record_id = ?", (record_id,)
        ).fetchone()
        assert tuple(row) == ("C24TAB",)
    finally:
        conn.close()


def test_an_answer_renews_the_side_row(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        file_id = pdf_file(conn, "a.pdf", "hash-a")
        record = invoice_record(levels={"invoice_serial": FieldLevel.CHECK})
        record_id = store(conn, file_id, "hash-a", record)
        assert _settled_of(conn, record_id) == 0
        answer = FieldAnswer(FieldState.CONFIRMED, ANSWERED)
        with UnitOfWork(conn) as uow:
            uow.field_answers.put(
                "hash-a", DocumentType.INVOICE, ("invoice_serial", 0), "C24TAA", answer
            )
            uow.fields.refresh("hash-a")
        assert _settled_of(conn, record_id) == 1
    finally:
        conn.close()


def _settled_of(conn: sqlite3.Connection, record_id: int) -> int:
    row = conn.execute("SELECT settled FROM invoice_records WHERE record_id = ?", (record_id,))
    return int(row.fetchone()[0])


def test_contract_rows_keep_their_columns_parties_and_copy_key(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        file_id = pdf_file(conn, "contract.pdf", "hash-c")
        record = full_contract(
            number="HD-001",
            signing=date(2026, 3, 4),
            end=date(2027, 3, 4),
            value=Decimal("150000000"),
            currency="VND",
            parties=(("Cong ty Sao Mai", TAX_A), ("Cong ty Hoa Lan", TAX_C)),
        )
        record_id = store(conn, file_id, "hash-c", record)
        columns = conn.execute(
            "SELECT number, main_date, end_date, currency, value, value_minor, value_settled, "
            "check_count FROM document_records WHERE id = ?",
            (record_id,),
        ).fetchone()
        assert tuple(columns) == (
            "HD-001",
            "2026-03-04",
            "2027-03-04",
            "VND",
            "150000000",
            15000000000,
            1,
            0,
        )
        parties = conn.execute(
            "SELECT position, name_key, tax_key FROM document_parties WHERE record_id = ? "
            "ORDER BY position",
            (record_id,),
        ).fetchall()
        assert [tuple(row) for row in parties] == [
            (0, "cong ty sao mai", TAX_A),
            (1, "cong ty hoa lan", TAX_C),
        ]
        key = conn.execute("SELECT copy_key FROM document_records WHERE id = ?", (record_id,))
        assert HEX_DIGEST.fullmatch(str(key.fetchone()[0]))
    finally:
        conn.close()
