"""Copies of one contract in the index (M15-T22, D-117): rows, totals, joins and splits.

Every file is one record. Two records are copies when their copy keys are equal, or, without a
key, when their content hashes are equal. The contract is counted once in the totals. The names,
numbers and tax codes are invented; the tax codes fail the official checksum.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path

from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldLevel,
    FieldState,
    RecordSource,
)
from docsearch.domain.document_lists import DocumentCriteria, DocumentSummary, ListSort
from docsearch.index.copy_queries import COPY_COUNT
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import (
    TAX_A,
    TAX_B,
    add_file,
    amount_read,
    answer,
    contract,
    date_read,
    open_index,
    store,
    text_read,
)

VALUE = Decimal("150000000")
PARTIES = (("Công ty Sao Mai", TAX_A), ("Công ty Hoa Lan", TAX_B))
ALL = DocumentCriteria()
VALUE_KEY = ("contract_value", 0)
Totals = tuple[tuple[object, ...], ...]


def deal(
    *,
    number: str | None = "HD-001",
    signing: date = date(2026, 3, 4),
    level: FieldLevel = FieldLevel.SURE,
) -> DocumentRecord:
    """A contract with two parties; the value is read at ``level``."""
    reads = []
    if number is not None:
        reads.append(text_read("contract_number", number))
    reads.append(date_read("signing_date", signing))
    reads.append(amount_read("contract_value", VALUE, level=level))
    reads.append(text_read("currency", "VND"))
    for index, (name, tax) in enumerate(PARTIES):
        reads.append(text_read("party_name", name, index=index))
        reads.append(text_read("party_tax_code", tax, index=index))
    return contract(*reads)


def put(conn: sqlite3.Connection, path: str, record: DocumentRecord, content_hash: str) -> int:
    """Store ``record`` for a new file with ``content_hash``; returns the record's file id."""
    file_id = add_file(conn, f"Synthetic/{path}", content_hash)
    store(conn, file_id, content_hash, record)
    return file_id


def rows(conn: sqlite3.Connection, criteria: DocumentCriteria = ALL) -> tuple[DocumentSummary, ...]:
    """Every row of the list (the lists in these tests are short)."""
    return UnitOfWork(conn).fields.list_page(criteria, ListSort.DATE_DESC, 100, 0)


def copies_of_rows(conn: sqlite3.Connection, criteria: DocumentCriteria = ALL) -> list[int]:
    """The copy count of each row, sorted."""
    return sorted(row.copies for row in rows(conn, criteria))


def totals(conn: sqlite3.Connection, criteria: DocumentCriteria = ALL) -> Totals:
    """Per currency as (currency, count, total, to_check, copies)."""
    return tuple(
        (line.currency, line.count, line.total, line.to_check, line.copies)
        for line in UnitOfWork(conn).fields.totals(criteria)
    )


def test_copies_are_two_rows_and_one_contract_in_the_totals(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(), "h-word")
        put(conn, "scan.pdf", deal(), "h-scan")

        assert len(rows(conn)) == 2
        assert copies_of_rows(conn) == [1, 1]
        assert totals(conn) == (("VND", 1, VALUE, 0, 1),)
    finally:
        conn.close()


def test_a_settled_copy_settles_an_unsettled_one(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(), "h-word")
        put(conn, "scan.pdf", deal(level=FieldLevel.CHECK), "h-scan")

        unsettled = [row for row in rows(conn) if not row.value_settled]
        assert len(unsettled) == 1 and unsettled[0].copies == 1
        assert totals(conn) == (("VND", 1, VALUE, 0, 1),)
    finally:
        conn.close()


def test_two_unsettled_copies_are_one_value_to_check(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(level=FieldLevel.CHECK), "h-word")
        put(conn, "scan.pdf", deal(level=FieldLevel.CHECK), "h-scan")

        assert copies_of_rows(conn) == [1, 1]
        assert totals(conn) == (("VND", 0, Decimal(0), 1, 1),)
    finally:
        conn.close()


def test_a_correction_splits_the_copies_and_undo_joins_them_again(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(), "h-word")
        put(conn, "scan.pdf", deal(), "h-scan")

        answer(conn, "h-word", VALUE_KEY, VALUE, FieldState.CORRECTED, value=Decimal("160000000"))
        assert copies_of_rows(conn) == [0, 0]
        assert totals(conn) == (("VND", 2, Decimal("310000000"), 0, 0),)

        with UnitOfWork(conn) as uow:
            uow.field_answers.remove("h-word", DocumentType.CONTRACT, VALUE_KEY)
            uow.fields.refresh("h-word")
        assert copies_of_rows(conn) == [1, 1]
        assert totals(conn) == (("VND", 1, VALUE, 0, 1),)
    finally:
        conn.close()


def test_a_rejected_value_leaves_the_other_copy_to_count(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(), "h-word")
        put(conn, "scan.pdf", deal(), "h-scan")

        answer(conn, "h-word", VALUE_KEY, VALUE, FieldState.REJECTED)

        assert copies_of_rows(conn) == [0, 0]
        assert totals(conn) == (("VND", 1, VALUE, 0, 0),)
    finally:
        conn.close()


def test_identical_files_without_a_number_are_copies(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "folder1/copy.docx", deal(number=None), "h-same")
        put(conn, "folder2/copy.docx", deal(number=None), "h-same")

        assert copies_of_rows(conn) == [1, 1]
        assert totals(conn) == (("VND", 1, VALUE, 0, 1),)

        put(conn, "folder3/other.docx", deal(number=None), "h-other")

        assert copies_of_rows(conn) == [0, 1, 1]
        assert totals(conn) == (("VND", 2, 2 * VALUE, 0, 1),)
    finally:
        conn.close()


def test_a_filter_that_hides_a_copy_keeps_the_total_and_shows_the_copy_count(
    tmp_path: Path,
) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(signing=date(2026, 3, 4)), "h-word")
        put(conn, "scan.pdf", deal(signing=date(2026, 5, 1)), "h-scan")
        later = DocumentCriteria(date_from=date(2026, 5, 1))

        assert copies_of_rows(conn, later) == [1]
        assert totals(conn, later) == (("VND", 1, VALUE, 0, 0),)
        assert totals(conn) == (("VND", 1, VALUE, 0, 1),)
    finally:
        conn.close()


def test_an_invoice_record_never_joins_a_contract(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "contract.docx", deal(number=None), "h-same")
        invoice_file = add_file(conn, "Synthetic/invoice.pdf", "h-same")
        invoice = DocumentRecord(DocumentType.INVOICE, RecordSource.TEXT, 1, ())
        invoice_record = store(conn, invoice_file, "h-same", invoice)

        assert copies_of_rows(conn) == [0]
        assert totals(conn) == (("VND", 1, VALUE, 0, 0),)
        copies = conn.execute(
            f"SELECT {COPY_COUNT} FROM document_records r WHERE r.id = ?", (invoice_record,)
        ).fetchone()
        assert copies == (0,)
    finally:
        conn.close()


def test_the_copy_count_is_found_through_the_copy_and_hash_indexes(tmp_path: Path) -> None:
    conn = open_index(tmp_path)
    try:
        put(conn, "word.docx", deal(), "h-word")
        plan = conn.execute(
            f"EXPLAIN QUERY PLAN SELECT {COPY_COUNT} FROM document_records r WHERE r.id = 1"
        ).fetchall()
    finally:
        conn.close()

    details = " ".join(str(row[-1]) for row in plan)
    assert "document_records_copy" in details
    assert "document_records_hash" in details
    assert "SCAN" not in details
