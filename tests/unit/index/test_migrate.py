"""Tests for forward-only migrations tracked by PRAGMA user_version."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from docsearch.index.db import connect
from docsearch.index.migrate import (
    Migration,
    MigrationError,
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
    validate_sequence,
)

EXPECTED_TABLES = frozenset(
    {
        "roots",
        "files",
        "pages",
        "pages_fts",
        "pages_exact",
        "removed_files",
        "failures",
        "runs",
    }
)


def _table_names(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {str(row[0]) for row in rows}


def _schema_snapshot(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    rows = conn.execute(
        "SELECT type, sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name"
    ).fetchall()
    return [(str(row[0]), str(row[1])) for row in rows]


def _write(folder: Path, name: str, sql: str) -> Path:
    path = folder / name
    path.write_text(sql, encoding="utf-8")
    return path


def test_fresh_database_migrates_to_latest_version(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        assert current_version(conn) == 15
        assert _table_names(conn) >= EXPECTED_TABLES | {"ocr_jobs", "pages_tri"}
    finally:
        conn.close()


def test_rerunning_migrations_is_a_no_op(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    conn = open_migrated_index(db_path)
    try:
        before = _schema_snapshot(conn)
    finally:
        conn.close()

    reopened = open_migrated_index(db_path)
    try:
        assert current_version(reopened) == 15
        assert apply_migrations(reopened, discover_migrations()) == 15
        assert _schema_snapshot(reopened) == before
    finally:
        reopened.close()


def test_packaged_migrations_start_with_initial_schema() -> None:
    steps = discover_migrations()
    assert [step.version for step in steps] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15]
    assert steps[0].name == "0001_initial.sql"
    assert "CREATE TABLE roots" in steps[0].sql
    assert steps[1].name == "0002_ocr_jobs.sql"
    assert steps[2].name == "0003_control.sql"
    assert steps[3].name == "0004_trigram.sql"
    assert steps[4].name == "0005_ocr_done_at.sql"
    assert steps[5].name == "0006_saved_searches.sql"


def test_discover_orders_by_version_and_reads_utf8(tmp_path: Path) -> None:
    _write(tmp_path, "0002_second.sql", "CREATE TABLE two (id INTEGER);\n")
    _write(tmp_path, "0001_first.sql", "-- Hợp đồng\nCREATE TABLE one (id INTEGER);\n")
    steps = discover_migrations(tmp_path)
    assert [step.name for step in steps] == ["0001_first.sql", "0002_second.sql"]
    assert "Hợp đồng" in steps[0].sql


def test_discover_rejects_bad_file_name(tmp_path: Path) -> None:
    _write(tmp_path, "initial.sql", "CREATE TABLE one (id INTEGER);")
    with pytest.raises(MigrationError, match="bad migration file name"):
        discover_migrations(tmp_path)


def test_discover_rejects_duplicate_versions(tmp_path: Path) -> None:
    _write(tmp_path, "0001_a.sql", "CREATE TABLE a (id INTEGER);")
    _write(tmp_path, "0001_b.sql", "CREATE TABLE b (id INTEGER);")
    with pytest.raises(MigrationError, match="gaps or duplicates"):
        discover_migrations(tmp_path)


def test_validate_sequence_rejects_gap() -> None:
    gapped = [
        Migration(1, "0001_a.sql", "SELECT 1;"),
        Migration(3, "0003_c.sql", "SELECT 1;"),
    ]
    with pytest.raises(MigrationError, match="gaps or duplicates"):
        validate_sequence(gapped)


def test_validate_sequence_accepts_empty() -> None:
    validate_sequence([])


def test_new_migration_is_applied_on_top_of_existing_schema(tmp_path: Path) -> None:
    first = Migration(1, "0001_a.sql", "CREATE TABLE alpha (id INTEGER PRIMARY KEY);")
    second = Migration(2, "0002_b.sql", "CREATE TABLE beta (id INTEGER PRIMARY KEY);")
    conn = connect(tmp_path / "index.db")
    try:
        assert apply_migrations(conn, [first]) == 1
        assert apply_migrations(conn, [first, second]) == 2
        assert {"alpha", "beta"} <= _table_names(conn)
    finally:
        conn.close()


def test_failed_migration_rolls_back_completely(tmp_path: Path) -> None:
    good = Migration(1, "0001_good.sql", "CREATE TABLE good (id INTEGER PRIMARY KEY);")
    broken = Migration(
        2,
        "0002_broken.sql",
        "CREATE TABLE partial (id INTEGER PRIMARY KEY);\nINSERT INTO no_such_table VALUES (1);",
    )
    conn = connect(tmp_path / "index.db")
    try:
        with pytest.raises(MigrationError, match=r"0002_broken\.sql failed"):
            apply_migrations(conn, [good, broken])
        assert current_version(conn) == 1
        assert conn.in_transaction is False
        assert "good" in _table_names(conn)
        assert "partial" not in _table_names(conn)
    finally:
        conn.close()


def test_database_from_newer_version_is_refused(tmp_path: Path) -> None:
    only = Migration(1, "0001_a.sql", "CREATE TABLE a (id INTEGER PRIMARY KEY);")
    conn = connect(tmp_path / "index.db")
    try:
        conn.execute("PRAGMA user_version = 5")
        with pytest.raises(MigrationError, match="newer DocSearch version"):
            apply_migrations(conn, [only])
        assert current_version(conn) == 5
        assert "a" not in _table_names(conn)
    finally:
        conn.close()


def test_open_migrated_index_propagates_failure(tmp_path: Path) -> None:
    broken = Migration(1, "0001_broken.sql", "CREATE TABLE t (;")
    with pytest.raises(MigrationError):
        open_migrated_index(tmp_path / "index.db", [broken])
