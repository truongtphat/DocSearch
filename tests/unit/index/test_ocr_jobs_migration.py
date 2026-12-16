"""Tests for migration 0002 (the ``ocr_jobs`` table) on fresh and existing databases."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileRecord
from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from docsearch.index.repositories import FileRepository

ROOT = Path("D:/Synthetic/Docs")


def _columns(conn: sqlite3.Connection) -> dict[str, tuple[str, int, int]]:
    """Map column name to (type, notnull, pk) for ``ocr_jobs``."""
    rows = conn.execute("PRAGMA table_info(ocr_jobs)").fetchall()
    return {str(row[1]): (str(row[2]), int(row[3]), int(row[5])) for row in rows}


def _index_names(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'index'").fetchall()
    return {str(row[0]) for row in rows}


def test_fresh_database_has_ocr_jobs_table_with_expected_columns(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        columns = _columns(conn)
        assert set(columns) == {
            "file_id",
            "page",
            "state",
            "attempts",
            "priority",
            "lease_until",
            "worker",
            "error",
            "done_at",
        }
        assert columns["file_id"] == ("INTEGER", 1, 1)
        assert columns["page"] == ("INTEGER", 1, 2)
        assert columns["state"] == ("TEXT", 1, 0)
        assert columns["attempts"] == ("INTEGER", 1, 0)
        assert columns["lease_until"] == ("TEXT", 0, 0)
        assert "ocr_jobs_state_idx" in _index_names(conn)
    finally:
        conn.close()


def test_existing_version_one_database_upgrades_and_keeps_its_files(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    conn = connect(db_path)
    try:
        apply_migrations(conn, steps[:1])
        root_id = FileRepository(conn).ensure_root(ROOT)
        FileRepository(conn).add(
            root_id, FileRecord(path=ROOT / "a.pdf", size=1, mtime_ns=2, kind=FileKind.PDF)
        )
    finally:
        conn.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == 11
        assert "ocr_jobs" in {
            str(row[0])
            for row in upgraded.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        remaining = upgraded.execute("SELECT COUNT(*) FROM files").fetchone()
        assert remaining is not None and int(remaining[0]) == 1
    finally:
        upgraded.close()


def test_rerunning_migration_two_is_a_no_op(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        before = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'ocr_jobs'").fetchone()
        assert apply_migrations(conn, discover_migrations()) == 11
        after = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'ocr_jobs'").fetchone()
        assert before == after
    finally:
        conn.close()


def test_deleting_a_file_cascades_to_its_ocr_jobs(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        root_id = FileRepository(conn).ensure_root(ROOT)
        added = FileRepository(conn).add(
            root_id, FileRecord(path=ROOT / "b.pdf", size=1, mtime_ns=2, kind=FileKind.PDF)
        )
        assert added.id is not None
        conn.execute("INSERT INTO ocr_jobs (file_id, page, priority) VALUES (?, 1, 0)", (added.id,))
        FileRepository(conn).delete(added.id)
        row = conn.execute("SELECT COUNT(*) FROM ocr_jobs").fetchone()
        assert row is not None and int(row[0]) == 0
    finally:
        conn.close()
