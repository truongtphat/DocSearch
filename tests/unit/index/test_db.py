"""Tests for the index connection factory and its pragmas."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.index.db import IndexDatabaseError, connect


def _pragma(db_path: Path, name: str) -> str:
    conn = connect(db_path)
    try:
        row = conn.execute(f"PRAGMA {name}").fetchone()
    finally:
        conn.close()
    return str(row[0])


def test_connect_sets_foreign_keys_and_busy_timeout(tmp_path: Path) -> None:
    conn = connect(tmp_path / "index.db")
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert conn.execute("PRAGMA busy_timeout").fetchone()[0] == 5000
    finally:
        conn.close()


def test_connect_sets_synchronous_normal(tmp_path: Path) -> None:
    # synchronous=NORMAL is reported as 1.
    assert _pragma(tmp_path / "index.db", "synchronous") == "1"


def test_connect_uses_wal_journal_on_disk(tmp_path: Path) -> None:
    assert _pragma(tmp_path / "index.db", "journal_mode").lower() == "wal"


def test_connect_is_autocommit(tmp_path: Path) -> None:
    conn = connect(tmp_path / "index.db")
    try:
        conn.execute("CREATE TABLE probe (id INTEGER PRIMARY KEY)")
        # With autocommit, a second connection sees the table immediately.
        other = connect(tmp_path / "index.db")
        try:
            row = other.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='probe'"
            ).fetchone()
        finally:
            other.close()
        assert row is not None
        assert conn.in_transaction is False
    finally:
        conn.close()


def test_connect_missing_parent_folder_raises(tmp_path: Path) -> None:
    target = tmp_path / "no-such-folder" / "index.db"
    with pytest.raises(IndexDatabaseError) as info:
        connect(target)
    assert info.value.path == target
    assert "cannot open" in info.value.message


def test_connect_memory_database_accepts_pragmas() -> None:
    conn = connect(Path(":memory:"))
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conn.close()
