"""Migration 0017 (M15-T42): an index from version 16 keeps its records, parties, answers and
read notes; the index for "needs checking" exists; the party condition runs as a subquery, not
per record.

Names, numbers and tax codes are invented.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import DocumentType, FieldAnswer, FieldLevel, FieldState
from docsearch.domain.document_lists import ReadOutcome
from docsearch.index.db import connect
from docsearch.index.field_filters import FieldCriteria, where_clause
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import (
    TAX_A,
    TAX_B,
    add_file,
    amount_read,
    contract,
    store,
    text_read,
)

BEFORE_0017: Final = 16
NOW: Final = datetime(2026, 6, 1, 9, 0, tzinfo=UTC)
CONTRACTS: Final = 120


def _index_names(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
    return {str(row[0]) for row in rows}


def _version_16_index(db_path: Path) -> int:
    """A version 16 index: one contract with two parties and a value to check, an answer and a
    read note, then bulk contracts so that the planner has counts to work with.

    Returns the file id of the first contract.
    """
    conn = connect(db_path)
    try:
        apply_migrations(conn, discover_migrations()[:BEFORE_0017])
        assert current_version(conn) == BEFORE_0017
        first = _store_contract(conn, 0, check=True)
        UnitOfWork(conn).field_answers.put(
            "hash-0",
            DocumentType.CONTRACT,
            ("title", 0),
            "Hợp đồng dịch vụ",
            FieldAnswer(FieldState.CONFIRMED, NOW),
        )
        with UnitOfWork(conn) as uow:
            uow.fields.note_read(
                file_id=first,
                content_hash="hash-0",
                rules_version=1,
                outcome=ReadOutcome.RECORD,
                reason=None,
                read_at=NOW,
            )
        for index in range(1, CONTRACTS):
            _store_contract(conn, index, check=index % 5 == 0)
        conn.commit()
        conn.execute("ANALYZE")
        conn.commit()
    finally:
        conn.close()
    return first


def _store_contract(conn: sqlite3.Connection, index: int, *, check: bool) -> int:
    file_id = add_file(conn, f"Synthetic/HD-{index}.pdf", f"hash-{index}")
    level = FieldLevel.CHECK if check else FieldLevel.SURE
    record = contract(
        text_read("contract_number", f"HD-{index}"),
        amount_read("contract_value", Decimal(1000 + index), level=level),
        text_read("currency", "VND"),
        text_read("party_name", "Công ty Sao Mai" if index % 2 else "Công ty Hoa Lan", index=0),
        text_read("party_tax_code", TAX_A if index % 2 else TAX_B, index=0),
        text_read("party_name", "Công ty Mộc Lan", index=1),
        text_read("party_tax_code", TAX_B, index=1),
    )
    store(conn, file_id, f"hash-{index}", record)
    return file_id


def test_upgrade_keeps_records_parties_answers_and_read_notes(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    first = _version_16_index(db_path)

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == 17
        assert "document_records_check" in _index_names(upgraded)
        assert upgraded.execute("SELECT COUNT(*) FROM document_records").fetchone() == (CONTRACTS,)
        assert upgraded.execute("SELECT COUNT(*) FROM document_parties").fetchone() == (
            2 * CONTRACTS,
        )
        assert upgraded.execute("SELECT COUNT(*) FROM field_answers").fetchone() == (1,)
        assert upgraded.execute("SELECT COUNT(*) FROM field_reads").fetchone() == (1,)
        assert UnitOfWork(upgraded).fields.get_by_file(first) is not None
        # The read note is kept: the first contract is not waiting to be read again.
        waiting = {item.file_id for item in UnitOfWork(upgraded).fields.unread(1, 1000)}
        assert first not in waiting
    finally:
        upgraded.close()


def _plan(conn: sqlite3.Connection, criteria: FieldCriteria) -> str:
    where, params = where_clause(criteria)
    sql = f"SELECT COUNT(*) FROM document_records r WHERE {where}"
    rows = conn.execute(f"EXPLAIN QUERY PLAN {sql}", params).fetchall()
    return " | ".join(str(row[3]) for row in rows)


def test_the_needs_checking_count_uses_the_new_index_and_the_party_count_is_not_correlated(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "index.db"
    _version_16_index(db_path)
    upgraded = open_migrated_index(db_path)
    try:
        checking = _plan(upgraded, FieldCriteria(doc_type="contract", needs_checking=True))
        party = _plan(upgraded, FieldCriteria(doc_type="contract", party_key="sao mai"))
        tax = _plan(upgraded, FieldCriteria(doc_type="contract", tax_key=TAX_A))
    finally:
        upgraded.close()
    assert "document_records_check" in checking, checking
    assert "CORRELATED" not in party, party
    assert "CORRELATED" not in tax, tax
