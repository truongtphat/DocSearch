"""Answers to read values (M15-T06): the table of joins, storage, sharing by hash and pruning.

The answer is never applied to a value the person did not see: each row of the table is tested
both with ``apply_answer`` and through a second read of the same file.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.domain.document_fields import (
    DocumentType,
    FieldAnswer,
    FieldLevel,
    FieldState,
    FieldValue,
)
from docsearch.domain.document_lists import DocumentCriteria
from docsearch.index.field_answers import FieldAnswerRepository, SavedAnswer, apply_answer
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import (
    HASH_A,
    HASH_B,
    T0,
    T1,
    add_file,
    amount_read,
    answer,
    contract,
    full_contract,
    open_index,
    row_count,
    store,
    text_read,
)

SEEN = Decimal("100")
NOW = Decimal("120")
KEY = ("contract_value", 0)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_index(tmp_path)
    yield db
    db.close()


def _stored(state: FieldState, value: FieldValue | None = None) -> SavedAnswer:
    """The answer to a read of SEEN, given as ``state``."""
    if state is FieldState.CORRECTED:
        answer_value: FieldValue | None = Decimal("90")
    else:
        answer_value = value
    return SavedAnswer("contract_value", 0, SEEN, FieldAnswer(state, T0, answer_value))


@pytest.mark.parametrize(
    ("state", "now", "expected_state", "expected_value"),
    [
        (FieldState.CONFIRMED, SEEN, FieldState.CONFIRMED, None),
        (FieldState.CONFIRMED, NOW, FieldState.CORRECTED, SEEN),
        (FieldState.CORRECTED, SEEN, FieldState.CORRECTED, Decimal("90")),
        (FieldState.CORRECTED, NOW, FieldState.CORRECTED, Decimal("90")),
        (FieldState.REJECTED, SEEN, FieldState.REJECTED, None),
        (FieldState.REJECTED, NOW, None, None),
    ],
)
def test_apply_answer_table(
    state: FieldState,
    now: Decimal,
    expected_state: FieldState | None,
    expected_value: Decimal | None,
) -> None:
    read = amount_read("contract_value", now)
    applied = apply_answer(read, _stored(state))
    if expected_state is None:
        assert applied is None
        return
    assert applied is not None
    assert applied.state is expected_state
    assert applied.value == expected_value
    assert applied.answered_at == T0


def test_a_stored_value_of_another_type_is_ignored_not_an_error() -> None:
    read = text_read("contract_value", "one hundred")
    for state in FieldState:
        if state is FieldState.READ:
            continue
        assert apply_answer(read, _stored(state)) is None


@pytest.mark.parametrize(
    ("state", "now", "expected_state", "expected_effective"),
    [
        (FieldState.CONFIRMED, SEEN, FieldState.CONFIRMED, SEEN),
        (FieldState.CONFIRMED, NOW, FieldState.CORRECTED, SEEN),
        (FieldState.CORRECTED, SEEN, FieldState.CORRECTED, Decimal("90")),
        (FieldState.CORRECTED, NOW, FieldState.CORRECTED, Decimal("90")),
        (FieldState.REJECTED, SEEN, FieldState.REJECTED, None),
        (FieldState.REJECTED, NOW, FieldState.READ, NOW),
    ],
)
def test_every_row_of_the_table_through_a_second_read(
    conn: sqlite3.Connection,
    state: FieldState,
    now: Decimal,
    expected_state: FieldState,
    expected_effective: Decimal | None,
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    store(conn, file_id, HASH_A, full_contract(value=SEEN))
    value = Decimal("90") if state is FieldState.CORRECTED else None
    answer(conn, HASH_A, KEY, SEEN, state, value=value)
    store(conn, file_id, HASH_A, full_contract(value=now))
    stored = UnitOfWork(conn).fields.get_by_file(file_id)
    assert stored is not None
    field = stored.record.get("contract_value")
    assert field is not None
    assert field.state is expected_state
    assert field.effective == expected_effective


def test_a_different_hash_gets_no_answer(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_B)
    store(conn, file_id, HASH_B, full_contract(value=SEEN))
    with UnitOfWork(conn) as uow:
        uow.field_answers.put(
            HASH_A,
            DocumentType.CONTRACT,
            KEY,
            SEEN,
            FieldAnswer(FieldState.CONFIRMED, T0),
        )
    stored = UnitOfWork(conn).fields.get_by_file(file_id)
    assert stored is not None
    field = stored.record.get("contract_value")
    assert field is not None and field.state is FieldState.READ


def test_two_files_with_the_same_content_share_the_answer(conn: sqlite3.Connection) -> None:
    first = add_file(conn, "Synthetic/1.pdf", HASH_A)
    second = add_file(conn, "Synthetic/2.pdf", HASH_A)
    store(conn, first, HASH_A, full_contract(value=SEEN))
    store(conn, second, HASH_A, full_contract(value=SEEN))
    answer(conn, HASH_A, KEY, SEEN, FieldState.CONFIRMED)
    for file_id in (first, second):
        stored = UnitOfWork(conn).fields.get_by_file(file_id)
        assert stored is not None
        field = stored.record.get("contract_value")
        assert field is not None and field.state is FieldState.CONFIRMED


def test_an_answer_of_another_type_is_ignored_when_the_read_changes_type(
    conn: sqlite3.Connection,
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    store(conn, file_id, HASH_A, full_contract(value=SEEN))
    answer(conn, HASH_A, ("payment_terms", 0), SEEN, FieldState.CONFIRMED)

    store(conn, file_id, HASH_A, contract(text_read("payment_terms", "thirty days")))
    stored = UnitOfWork(conn).fields.get_by_file(file_id)
    assert stored is not None
    field = stored.record.get("payment_terms")
    assert field is not None and field.state is FieldState.READ


def test_put_refuses_a_corrected_value_of_another_type(conn: sqlite3.Connection) -> None:
    with UnitOfWork(conn) as uow, pytest.raises(ValueError, match="type"):
        uow.field_answers.put(
            HASH_A,
            DocumentType.CONTRACT,
            KEY,
            SEEN,
            FieldAnswer(FieldState.CORRECTED, T0, "a text"),
        )


def test_put_keeps_the_answer_time_and_remove_reports_it(conn: sqlite3.Connection) -> None:
    repo = FieldAnswerRepository(conn)
    when = datetime(2026, 5, 3, 8, 30, tzinfo=UTC)
    with UnitOfWork(conn):
        repo.put(HASH_A, DocumentType.CONTRACT, KEY, SEEN, FieldAnswer(FieldState.CONFIRMED, when))
    saved = repo.for_hash(HASH_A, DocumentType.CONTRACT)
    assert [item.answer.answered_at for item in saved] == [when]
    assert saved[0].read_value == SEEN
    with UnitOfWork(conn):
        assert repo.remove(HASH_A, DocumentType.CONTRACT, KEY) is True
        assert repo.remove(HASH_A, DocumentType.CONTRACT, KEY) is False


def test_prune_waits_until_no_file_has_the_hash(conn: sqlite3.Connection) -> None:
    first = add_file(conn, "Synthetic/1.pdf", HASH_A)
    store(conn, first, HASH_A, full_contract(value=SEEN))
    answer(conn, HASH_A, KEY, SEEN, FieldState.CONFIRMED, when=T1)
    second = add_file(conn, "Synthetic/2.pdf", HASH_A)
    conn.execute("DELETE FROM files WHERE id = ?", (first,))
    assert row_count(conn, "document_records") == 0
    with UnitOfWork(conn) as uow:
        assert uow.field_answers.prune() == 0
    assert row_count(conn, "field_answers") == 1
    conn.execute("DELETE FROM files WHERE id = ?", (second,))
    with UnitOfWork(conn) as uow:
        assert uow.field_answers.prune() == 1
    assert row_count(conn, "field_answers") == 0


def test_a_sure_amount_with_an_unchecked_currency_waits_until_the_currency_is_answered(
    conn: sqlite3.Connection,
) -> None:
    file_id = add_file(conn, "Synthetic/a.pdf", HASH_A)
    record = contract(
        amount_read("contract_value", Decimal("1250")),
        text_read("currency", "VND", level=FieldLevel.CHECK),
    )
    store(conn, file_id, HASH_A, record)
    fields = UnitOfWork(conn).fields
    (before,) = fields.totals(DocumentCriteria())
    assert (before.currency, before.count, before.to_check) == ("VND", 0, 1)
    answer(conn, HASH_A, ("currency", 0), "VND", FieldState.CORRECTED, value="USD")
    (after,) = fields.totals(DocumentCriteria())
    assert (after.currency, after.count, after.total) == ("USD", 1, Decimal("1250"))
