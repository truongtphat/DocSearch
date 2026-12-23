"""Safety rule for repeated fields (M15-T10): an answer keyed by position stays with its party.

Party answers are keyed by (name, position). When a re-read orders the parties differently, the
value at the same position changes, so the answer must not apply and the field is asked again.
Single fields keep the rules of M15-T06.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.domain.document_fields import DocumentRecord, FieldAnswer, FieldState, FieldValue
from docsearch.index.field_answers import SavedAnswer, apply_answer
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import (
    HASH_A,
    add_file,
    amount_read,
    answer,
    contract,
    open_index,
    store,
    text_read,
)

T0 = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
FIRST = "Synthetic Trading Co"
SECOND = "Sample Logistics Ltd"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_index(tmp_path)
    yield db
    db.close()


def _saved(name: str, seen: FieldValue, state: FieldState, value: FieldValue | None) -> SavedAnswer:
    return SavedAnswer(name, 0, seen, FieldAnswer(state, T0, value))


@pytest.mark.parametrize(
    ("state", "value"),
    [
        (FieldState.CONFIRMED, None),
        (FieldState.CORRECTED, "Corrected Name Ltd"),
        (FieldState.REJECTED, None),
    ],
)
def test_a_party_answer_does_not_apply_to_another_party_value(
    state: FieldState, value: FieldValue | None
) -> None:
    read = text_read("party_name", SECOND, index=0)
    assert apply_answer(read, _saved("party_name", FIRST, state, value)) is None


def test_a_party_answer_still_applies_to_the_same_value() -> None:
    read = text_read("party_name", FIRST, index=0)
    applied = apply_answer(read, _saved("party_name", FIRST, FieldState.CONFIRMED, None))
    assert applied is not None
    assert applied.state is FieldState.CONFIRMED


def test_a_single_field_keeps_its_behaviour_when_the_value_changes() -> None:
    read = amount_read("contract_value", Decimal("120"))
    stored = _saved("contract_value", Decimal("100"), FieldState.CONFIRMED, None)
    applied = apply_answer(read, stored)
    assert applied is not None
    assert applied.state is FieldState.CORRECTED
    assert applied.value == Decimal("100")


def test_parties_swapped_by_a_re_read_get_no_answer(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "contracts/synthetic-a.pdf", HASH_A)
    store(conn, file_id, HASH_A, _parties(FIRST, SECOND))
    answer(conn, HASH_A, ("party_name", 0), FIRST, FieldState.CONFIRMED)
    store(conn, file_id, HASH_A, _parties(SECOND, FIRST))
    with UnitOfWork(conn) as uow:
        stored = uow.fields.get_by_file(file_id)
    assert stored is not None
    first = stored.record.get("party_name", 0)
    assert first is not None
    assert first.read.value == SECOND
    assert first.answer is None
    assert first.effective == SECOND


def test_parties_in_the_same_order_keep_the_answer(conn: sqlite3.Connection) -> None:
    file_id = add_file(conn, "contracts/synthetic-b.pdf", HASH_A)
    store(conn, file_id, HASH_A, _parties(FIRST, SECOND))
    answer(conn, HASH_A, ("party_name", 0), FIRST, FieldState.CONFIRMED)
    store(conn, file_id, HASH_A, _parties(FIRST, SECOND))
    with UnitOfWork(conn) as uow:
        stored = uow.fields.get_by_file(file_id)
    assert stored is not None
    first = stored.record.get("party_name", 0)
    assert first is not None
    assert first.state is FieldState.CONFIRMED


def _parties(first: str, second: str) -> DocumentRecord:
    return contract(
        text_read("party_name", first, index=0), text_read("party_name", second, index=1)
    )
