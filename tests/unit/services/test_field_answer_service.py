"""Confirm, correct, reject and undo (M15-T10): each action, its refusals, sharing and survival.

Names, numbers and tax codes are invented. The tax codes fail the official checksum. The index
and the export are real files in the test folder; the user's original is a file the service never
opens, and its bytes and modification time are checked.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path

import pytest
from openpyxl import load_workbook

from docsearch.common.errors import FieldAnswerCode, FieldAnswerError
from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_fields import DocumentField, FieldState
from docsearch.index.field_repository import FieldRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.contracts import ContractService
from docsearch.services.field_answers import (
    NO_INDEX,
    NOTHING_TO_UNDO,
    READ_AGAIN,
    UNKNOWN_FIELD,
    UNKNOWN_RECORD,
    FieldAnswerService,
)
from tests.unit.index.field_support import (
    HASH_A,
    HASH_B,
    T1,
    add_file,
    full_contract,
    open_index,
    row_count,
    store,
)

VALUE_KEY = ("contract_value", 0)
TITLE_KEY = ("title", 0)
MISSING_KEY = ("payment_terms", 0)


@dataclass
class Env:
    """A synthetic index with one contract, the service on it, and the paths used."""

    conn: sqlite3.Connection
    db_path: Path
    file_id: int
    record_id: int
    service: FieldAnswerService
    contracts: ContractService
    original: Path


@pytest.fixture
def env(tmp_path: Path) -> Iterator[Env]:
    conn = open_index(tmp_path)
    db_path = tmp_path / "index.db"
    original = tmp_path / "docs" / "synthetic-one.pdf"
    original.parent.mkdir()
    original.write_bytes(b"%PDF synthetic original\n")
    file_id = add_file(conn, str(original), HASH_A)
    record_id = store(conn, file_id, HASH_A, full_contract())

    def connect() -> sqlite3.Connection:
        return open_migrated_index(db_path)

    service = FieldAnswerService(connect, index_exists=lambda: True, now=lambda: T1)
    contracts = ContractService(connect, index_exists=lambda: True)
    yield Env(conn, db_path, file_id, record_id, service, contracts, original)
    conn.close()


def _view(env: Env, name: str) -> tuple[object, ...]:
    """What the lists, the totals and the export show now."""
    page = env.contracts.list(ContractQuery())
    totals = env.contracts.totals(ContractQuery())
    target = env.original.parent / f"{name}.xlsx"
    env.contracts.export_xlsx(ContractQuery(), target, overwrite=True)
    return (page.items, totals, _workbook_cells(target))


def _workbook_cells(path: Path) -> tuple[object, ...]:
    workbook = load_workbook(path)
    try:
        return tuple(
            tuple(tuple(row) for row in sheet.iter_rows(values_only=True))
            for sheet in workbook.worksheets
        )
    finally:
        workbook.close()


def _stored_field(env: Env, key: tuple[str, int]) -> DocumentField:
    with UnitOfWork(env.conn) as uow:
        stored = uow.fields.get(env.record_id)
    assert stored is not None
    field = stored.record.get(key[0], key[1])
    assert field is not None
    return field


ACTIONS: dict[str, Callable[[FieldAnswerService, int], DocumentField]] = {
    "confirm": lambda service, rid: service.confirm(rid, VALUE_KEY),
    "correct": lambda service, rid: service.correct(rid, VALUE_KEY, "151000000"),
    "reject": lambda service, rid: service.reject(rid, VALUE_KEY),
}


@pytest.mark.parametrize("action", list(ACTIONS))
def test_an_action_and_its_undo_give_the_former_list_totals_and_export(
    env: Env, action: str
) -> None:
    before = _view(env, "before")
    ACTIONS[action](env.service, env.record_id)
    changed = _view(env, "changed")
    after = env.service.undo(env.record_id, VALUE_KEY)
    assert _view(env, "after") == before
    assert after.state is FieldState.READ
    if action != "confirm":
        assert changed != before


def test_confirm_returns_the_field_with_its_time(env: Env) -> None:
    field = env.service.confirm(env.record_id, VALUE_KEY)
    assert field.state is FieldState.CONFIRMED
    assert field.answer is not None
    assert field.answer.answered_at == T1
    assert field.effective == Decimal("150000000")


def test_correct_stores_the_typed_value_as_in_use(env: Env) -> None:
    field = env.service.correct(env.record_id, VALUE_KEY, "1.250")
    assert field.state is FieldState.CORRECTED
    assert field.read.value == Decimal("150000000")
    assert field.effective == Decimal("1250.00")


def test_correct_to_the_value_read_is_stored_as_confirmed(env: Env) -> None:
    field = env.service.correct(env.record_id, VALUE_KEY, "150.000.000")
    assert field.state is FieldState.CONFIRMED
    assert field.effective == Decimal("150000000")


def test_a_second_answer_replaces_the_first(env: Env) -> None:
    env.service.correct(env.record_id, VALUE_KEY, "151000000")
    field = env.service.reject(env.record_id, VALUE_KEY)
    assert field.state is FieldState.REJECTED
    assert row_count(env.conn, "field_answers") == 1


def test_seen_that_differs_from_the_read_value_is_refused_and_nothing_stored(env: Env) -> None:
    with pytest.raises(FieldAnswerError) as caught:
        env.service.confirm(env.record_id, VALUE_KEY, seen=Decimal("1"))
    assert str(caught.value) == READ_AGAIN
    assert row_count(env.conn, "field_answers") == 0


def test_seen_that_matches_the_read_value_is_accepted(env: Env) -> None:
    field = env.service.reject(env.record_id, VALUE_KEY, seen=Decimal("150000000"))
    assert field.state is FieldState.REJECTED


def test_undo_without_an_answer_is_refused(env: Env) -> None:
    with pytest.raises(FieldAnswerError) as caught:
        env.service.undo(env.record_id, VALUE_KEY)
    assert str(caught.value) == NOTHING_TO_UNDO


def test_unknown_record_field_and_missing_index_are_plain_errors(env: Env) -> None:
    with pytest.raises(FieldAnswerError) as unknown_record:
        env.service.confirm(999_999, VALUE_KEY)
    assert str(unknown_record.value) == UNKNOWN_RECORD
    with pytest.raises(FieldAnswerError) as unknown_field:
        env.service.confirm(env.record_id, MISSING_KEY)
    assert str(unknown_field.value) == UNKNOWN_FIELD
    no_index = FieldAnswerService(
        lambda: open_migrated_index(env.db_path), index_exists=lambda: False, now=lambda: T1
    )
    with pytest.raises(FieldAnswerError) as missing:
        no_index.confirm(env.record_id, VALUE_KEY)
    assert str(missing.value) == NO_INDEX


def test_a_failure_in_the_middle_stores_nothing(env: Env, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(self: FieldRepository, content_hash: str) -> int:
        raise RuntimeError("simulated failure after the answer was written")

    monkeypatch.setattr(FieldRepository, "refresh", fail)
    with pytest.raises(RuntimeError):
        env.service.reject(env.record_id, VALUE_KEY)
    assert row_count(env.conn, "field_answers") == 0
    assert _stored_field(env, VALUE_KEY).state is FieldState.READ


def test_two_files_with_the_same_content_share_the_answer(env: Env) -> None:
    second_id = add_file(env.conn, str(env.original.parent / "synthetic-two.pdf"), HASH_A)
    store(env.conn, second_id, HASH_A, full_contract())
    env.service.reject(env.record_id, VALUE_KEY)
    with UnitOfWork(env.conn) as uow:
        second = uow.fields.get_by_file(second_id)
    assert second is not None
    field = second.record.get("contract_value", 0)
    assert field is not None
    assert field.state is FieldState.REJECTED


def test_an_answer_survives_an_index_pass_and_a_newer_rules_version(env: Env) -> None:
    env.service.confirm(env.record_id, VALUE_KEY)
    store(env.conn, env.file_id, HASH_A, full_contract())
    assert _stored_field(env, VALUE_KEY).state is FieldState.CONFIRMED
    newer = replace(full_contract(), rules_version=2)
    store(env.conn, env.file_id, HASH_A, newer)
    assert _stored_field(env, VALUE_KEY).state is FieldState.CONFIRMED


def test_changed_content_is_a_new_record_without_the_answer(env: Env) -> None:
    env.service.confirm(env.record_id, VALUE_KEY)
    changed = full_contract(value=Decimal("150000001"))
    store(env.conn, env.file_id, HASH_B, changed)
    field = _stored_field(env, VALUE_KEY)
    assert field.state is FieldState.READ
    assert field.read.value == Decimal("150000001")


def test_the_original_file_keeps_its_bytes_and_modification_time(env: Env) -> None:
    before = env.original.stat()
    content = env.original.read_bytes()
    env.service.confirm(env.record_id, VALUE_KEY)
    env.service.correct(env.record_id, TITLE_KEY, "Hợp đồng mới")
    env.service.reject(env.record_id, VALUE_KEY)
    env.service.undo(env.record_id, VALUE_KEY)
    after = env.original.stat()
    assert env.original.read_bytes() == content
    assert after.st_mtime_ns == before.st_mtime_ns
    assert after.st_size == before.st_size


def test_each_refusal_of_an_answer_carries_its_code(env: Env) -> None:
    with pytest.raises(FieldAnswerError) as read_again:
        env.service.confirm(env.record_id, VALUE_KEY, seen=Decimal("1"))
    assert read_again.value.code is FieldAnswerCode.READ_AGAIN
    with pytest.raises(FieldAnswerError) as nothing:
        env.service.undo(env.record_id, VALUE_KEY)
    assert nothing.value.code is FieldAnswerCode.NOTHING_TO_UNDO
    with pytest.raises(FieldAnswerError) as unknown_record:
        env.service.confirm(999_999, VALUE_KEY)
    assert unknown_record.value.code is FieldAnswerCode.UNKNOWN_RECORD
    with pytest.raises(FieldAnswerError) as unknown_field:
        env.service.confirm(env.record_id, MISSING_KEY)
    assert unknown_field.value.code is FieldAnswerCode.UNKNOWN_FIELD
    no_index = FieldAnswerService(
        lambda: open_migrated_index(env.db_path), index_exists=lambda: False, now=lambda: T1
    )
    with pytest.raises(FieldAnswerError) as missing:
        no_index.confirm(env.record_id, VALUE_KEY)
    assert missing.value.code is FieldAnswerCode.NO_INDEX
