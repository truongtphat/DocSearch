"""Migration 0014 (M15-T22): an index from version 13 keeps its records and answers, every file
is read again, and the next write stores the copy key.

The contract is synthetic: invented names, numbers and tax codes that fail the checksum.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import TAX_A, TAX_B, full_contract, store

BEFORE_0014: Final = 13
READ_AT: Final = "2026-06-01T09:00:00+00:00"


def _insert_version_13_data(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO roots (path) VALUES ('Synthetic')")
    conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state, hash) "
        "VALUES (1, 'Synthetic/a.pdf', 10, 20, 'pdf', 'complete', 'hash-old')"
    )
    conn.execute(
        "INSERT INTO document_records (file_id, content_hash, doc_type, source, rules_version, "
        "title, number, currency, value, value_minor, value_settled, check_count) "
        "VALUES (1, 'hash-old', 'contract', 'text', 1, 'Synthetic title', 'HD-001', 'VND', "
        "'150000000', 15000000000, 1, 0)"
    )
    conn.execute(
        "INSERT INTO field_answers (content_hash, doc_type, name, position, state, answered_at, "
        "read_kind, read_value, value_kind, value) VALUES ('hash-old', 'contract', 'title', 0, "
        f"'corrected', '{READ_AT}', 'text', 'Old title', 'text', 'Synthetic title')"
    )
    conn.execute(
        "INSERT INTO field_reads (file_id, content_hash, rules_version, outcome, reason, read_at) "
        f"VALUES (1, 'hash-old', 1, 'record', NULL, '{READ_AT}')"
    )


def _count(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
    return int(str(row[0]))


def _index_names(conn: sqlite3.Connection) -> set[str]:
    return {
        str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
    }


def test_upgrade_keeps_records_and_answers_and_asks_for_a_read_of_every_file(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    assert steps[BEFORE_0014].name == "0014_contract_copies.sql"
    before = connect(db_path)
    try:
        apply_migrations(before, steps[:BEFORE_0014])
        assert current_version(before) == BEFORE_0014
        _insert_version_13_data(before)
        before.commit()
    finally:
        before.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps) == 16
        assert _count(upgraded, "document_records") == 1
        assert _count(upgraded, "field_answers") == 1
        assert _count(upgraded, "field_reads") == 0
        assert upgraded.execute("SELECT copy_key FROM document_records").fetchone() == (None,)
        assert "document_records_copy" in _index_names(upgraded)
        waiting = UnitOfWork(upgraded).fields.unread(rules_version=1, limit=10)
        assert [item.file_id for item in waiting] == [1]
    finally:
        upgraded.close()


def test_the_next_write_stores_the_copy_key(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    before = connect(db_path)
    try:
        apply_migrations(before, discover_migrations()[:BEFORE_0014])
        _insert_version_13_data(before)
        before.commit()
    finally:
        before.close()

    upgraded = open_migrated_index(db_path)
    try:
        record = full_contract(
            number="HD-001", parties=(("Công ty Sao Mai", TAX_A), ("Công ty Hoa Lan", TAX_B))
        )
        store(upgraded, 1, "hash-old", record)

        key = upgraded.execute("SELECT copy_key FROM document_records").fetchone()
        assert key is not None and key[0] is not None
        assert _count(upgraded, "field_answers") == 1
    finally:
        upgraded.close()
