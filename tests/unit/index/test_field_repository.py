"""Field repository (M15-T06): round trip of records, amounts, refusals, cascades and read notes."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    FieldLevel,
    FieldState,
    ReadField,
    RecordSource,
)
from docsearch.domain.document_lists import DocumentCriteria, ReadOutcome
from docsearch.index.db import TransactionError
from docsearch.index.field_repository import FieldRepository
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import (
    HASH_A,
    HASH_B,
    T0,
    add_file,
    amount_read,
    contract,
    date_read,
    full_contract,
    highlight,
    open_index,
    row_count,
    store,
    text_read,
)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_index(tmp_path)
    yield db
    db.close()


def _stored_value_minor(conn: sqlite3.Connection, file_id: int) -> object:
    row = conn.execute(
        "SELECT value_minor FROM document_records WHERE file_id = ?", (file_id,)
    ).fetchone()
    return row[0]


def test_round_trip_keeps_text_date_decimal_span_box_and_reasons(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    party = ReadField(
        "party_name", "Công ty Sao Mai", "Công ty Sao Mai", 2, FieldLevel.SURE, 0, None,
        highlight(), ("label_found",),
    )  # fmt: skip
    expected = contract(
        text_read("title", "Hợp đồng"),
        date_read("signing_date", date(2026, 3, 4), level=FieldLevel.CHECK),
        amount_read("contract_value", Decimal("1500000.50")),
        party,
        source=RecordSource.SCAN,
    )
    record_id = store(conn, file_id, HASH_A, expected)
    stored = UnitOfWork(conn).fields.get(record_id)
    assert stored is not None
    assert (stored.file_id, stored.content_hash) == (file_id, HASH_A)
    assert stored.record.doc_type is DocumentType.CONTRACT
    assert stored.record.source is RecordSource.SCAN
    assert set(stored.record.fields) == set(expected.fields)


def test_reads_of_a_page_keep_their_kinds_in_the_table(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    store(conn, file_id, HASH_A, full_contract())
    kinds = dict(
        conn.execute("SELECT name, value_kind FROM document_fields").fetchall()
    )  # name -> kind of the last row with that name
    assert kinds["signing_date"] == "date"
    assert kinds["contract_value"] == "decimal"
    assert kinds["title"] == "text"


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("-1500.50"),
        Decimal("999999999999999.99"),
        Decimal("0.01"),
        Decimal("-999999999999999.99"),
    ],
)
def test_negative_and_very_large_amounts_round_trip_exactly(
    conn: sqlite3.Connection, amount: Decimal
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    record_id = store(conn, file_id, HASH_A, full_contract(value=amount))
    stored = UnitOfWork(conn).fields.get(record_id)
    assert stored is not None
    value = stored.record.get("contract_value")
    assert value is not None and value.read.value == amount
    assert _stored_value_minor(conn, file_id) == int(amount.scaleb(2))


@pytest.mark.parametrize("amount", [Decimal("1000000000000000"), Decimal("1.005")])
def test_an_amount_minor_units_cannot_hold_keeps_the_record_but_enters_no_total(
    conn: sqlite3.Connection, amount: Decimal
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    record_id = store(conn, file_id, HASH_A, full_contract(value=amount))
    fields = UnitOfWork(conn).fields
    stored = fields.get(record_id)
    assert stored is not None
    value = stored.record.get("contract_value")
    assert value is not None and value.read.value == amount
    assert _stored_value_minor(conn, file_id) is None
    (total,) = fields.totals(DocumentCriteria())
    assert (total.count, total.total, total.to_check) == (0, Decimal(0), 1)


def test_answers_inside_the_record_are_refused(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    read = text_read("title", "Hợp đồng")
    answered = DocumentRecord(
        DocumentType.CONTRACT,
        RecordSource.TEXT,
        1,
        (DocumentField(read, FieldAnswer(FieldState.CONFIRMED, T0)),),
    )
    with pytest.raises(ValueError, match="answers"):
        store(conn, file_id, HASH_A, answered)


def test_replace_needs_a_transaction(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    repo = FieldRepository(conn, lambda text: text.lower())
    with pytest.raises(TransactionError):
        repo.replace_for_file(file_id, HASH_A, full_contract())


def test_replace_keeps_one_record_per_file(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    store(conn, file_id, HASH_A, full_contract(number="HD-001"))
    second = store(conn, file_id, HASH_A, full_contract(number="HD-002"))
    assert row_count(conn, "document_records") == 1
    stored = UnitOfWork(conn).fields.get(second)
    assert stored is not None and stored.record.get("contract_number") is not None
    assert row_count(conn, "document_fields") == len(stored.record.fields)


def test_deleting_the_file_removes_record_fields_parties_and_note(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    store(conn, file_id, HASH_A, full_contract())
    with UnitOfWork(conn) as uow:
        uow.fields.note_read(
            file_id=file_id,
            content_hash=HASH_A,
            rules_version=1,
            outcome=ReadOutcome.RECORD,
            reason=None,
            read_at=T0,
        )
    assert row_count(conn, "document_parties") == 1
    conn.execute("DELETE FROM files WHERE id = ?", (file_id,))
    for table in ("document_records", "document_fields", "document_parties", "field_reads"):
        assert row_count(conn, table) == 0, table


def test_get_by_file_and_unknown_ids(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    record_id = store(conn, file_id, HASH_A, full_contract())
    repo = UnitOfWork(conn).fields
    by_file = repo.get_by_file(file_id)
    assert by_file is not None and by_file.id == record_id
    assert repo.get(record_id + 99) is None
    assert repo.get_by_file(file_id + 99) is None


def test_a_record_of_a_type_without_list_fields_has_empty_list_columns(
    conn: sqlite3.Connection,
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    invoice = DocumentRecord(
        DocumentType.INVOICE,
        RecordSource.TEXT,
        1,
        (DocumentField(text_read("title", "Hóa đơn")),),
    )
    store(conn, file_id, HASH_A, invoice)
    row = conn.execute(
        "SELECT title, value, value_settled FROM document_records WHERE file_id = ?", (file_id,)
    ).fetchone()
    assert tuple(row) == (None, None, 0)


def _three_files(conn: sqlite3.Connection) -> tuple[int, int, int, int]:
    """Indexed file with hash A, indexed file with hash B, a pending file, an unhashed one."""
    first = add_file(conn, "Synthetic/1.pdf", HASH_A)
    second = add_file(conn, "Synthetic/2.pdf", HASH_B)
    pending = add_file(conn, "Synthetic/3.pdf", HASH_A, state="pending")
    unhashed = add_file(conn, "Synthetic/4.pdf", None)
    return first, second, pending, unhashed


def _note(conn: sqlite3.Connection, file_id: int, content_hash: str, rules: int) -> None:
    with UnitOfWork(conn) as uow:
        uow.fields.note_read(
            file_id=file_id,
            content_hash=content_hash,
            rules_version=rules,
            outcome=ReadOutcome.NONE,
            reason=None,
            read_at=T0,
        )


def test_unread_lists_new_changed_and_outdated_files_only(conn: sqlite3.Connection) -> None:
    first, second, _pending, _unhashed = _three_files(conn)
    repo = UnitOfWork(conn).fields
    assert [item.file_id for item in repo.unread(1, 10)] == [first, second]
    _note(conn, first, HASH_A, 1)
    assert [item.file_id for item in repo.unread(1, 10)] == [second]
    _note(conn, second, "old-hash", 1)
    assert [item.file_id for item in repo.unread(1, 10)] == [second]
    assert [item.file_id for item in repo.unread(2, 10)] == [first, second]
    _note(conn, first, HASH_A, 2)
    _note(conn, second, HASH_B, 2)
    assert repo.unread(2, 10) == ()


def test_unread_pages_by_id_without_overlap(conn: sqlite3.Connection) -> None:
    first, second, _pending, _unhashed = _three_files(conn)
    repo = UnitOfWork(conn).fields
    page_one = repo.unread(1, limit=1)
    assert [item.file_id for item in page_one] == [first]
    page_two = repo.unread(1, limit=1, after_id=first)
    assert [item.file_id for item in page_two] == [second]
    assert repo.unread(1, limit=1, after_id=second) == ()


def test_note_read_replaces_the_note_of_a_file(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/1.pdf", HASH_A)
    _note(conn, file_id, HASH_A, 1)
    _note(conn, file_id, HASH_A, 2)
    rows = conn.execute("SELECT rules_version, outcome FROM field_reads").fetchall()
    assert rows == [(2, "none")]


def test_the_raw_row_holds_the_type_and_the_number(
    conn: sqlite3.Connection,
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    store(conn, file_id, HASH_A, full_contract(number="HD-010"))
    raw = conn.execute("SELECT doc_type, number FROM document_records").fetchone()
    assert tuple(raw) == ("contract", "HD-010")


def test_unread_includes_a_failed_file_only_when_some_pages_have_text(
    conn: sqlite3.Connection,
) -> None:
    partly = add_file(conn, "Synthetic/partly.pdf", "hash-p", state="failed")
    add_file(conn, "Synthetic/broken.pdf", "hash-b", state="failed")
    add_file(conn, "Synthetic/waiting.pdf", "hash-w", state="ocr_pending")
    conn.execute(
        "INSERT INTO pages (file_id, number, text_original, text_search, source) "
        "VALUES (?, 1, 'x', 'x', 'ocr')",
        (partly,),
    )
    assert [item.file_id for item in UnitOfWork(conn).fields.unread(1, 10)] == [partly]
