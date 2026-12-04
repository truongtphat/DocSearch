"""Migration 0004 (``pages_tri``, the trigram table of fuzzy search), new and existing indexes."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from docsearch.domain.enums import FileKind
from docsearch.index.db import IndexConnection, connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from tests.unit.search._index_seed import add_file, local_ns, make_page

SCHEMA_VERSION = 5


def _trigram_rowids(conn: IndexConnection, gram: str) -> list[int]:
    rows = conn.execute(
        "SELECT rowid FROM pages_tri WHERE pages_tri MATCH ? ORDER BY rowid", (f'"{gram}"',)
    ).fetchall()
    return [int(str(row[0])) for row in rows]


def _page_id(conn: IndexConnection, file_id: int) -> int:
    row = conn.execute("SELECT id FROM pages WHERE file_id = ?", (file_id,)).fetchone()
    assert row is not None
    return int(str(row[0]))


def test_bundled_sqlite_supports_the_trigram_tokenizer(tmp_path: Path) -> None:
    assert sqlite3.sqlite_version_info >= (3, 34, 0)
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        row = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'pages_tri'").fetchone()
        assert row is not None and "trigram" in str(row[0])
    finally:
        conn.close()


def test_schema_version_is_five_and_the_trigram_triggers_exist(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        assert current_version(conn) == SCHEMA_VERSION
        names = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger'")
        }
        assert {"pages_tri_ai", "pages_tri_ad", "pages_tri_au"} <= names
    finally:
        conn.close()


def test_inserted_page_is_found_by_its_trigrams(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        file_id = add_file(
            conn,
            Path("D:\\Tai lieu\\tri_insert.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "alpha beta gamma")],
        )
        assert _trigram_rowids(conn, "bet") == [_page_id(conn, file_id)]
    finally:
        conn.close()


def test_updated_page_text_replaces_its_trigrams(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        file_id = add_file(
            conn,
            Path("D:\\Tai lieu\\tri_update.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "alpha beta gamma")],
        )
        page_id = _page_id(conn, file_id)
        with conn:
            conn.execute("UPDATE pages SET text_search = 'delta epsilon' WHERE id = ?", (page_id,))
        assert _trigram_rowids(conn, "bet") == []
        assert _trigram_rowids(conn, "gam") == []
        assert _trigram_rowids(conn, "eps") == [page_id]
    finally:
        conn.close()


def test_deleted_page_leaves_the_trigram_table(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        file_id = add_file(
            conn,
            Path("D:\\Tai lieu\\tri_delete.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "alpha beta gamma")],
        )
        page_id = _page_id(conn, file_id)
        with conn:
            conn.execute("DELETE FROM pages WHERE id = ?", (page_id,))
        assert _trigram_rowids(conn, "gam") == []
    finally:
        conn.close()


def test_pages_stored_before_the_migration_are_indexed_by_it(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    conn = connect(db_path)
    try:
        apply_migrations(conn, steps[:3])
        file_id = add_file(
            conn,
            Path("D:\\Tai lieu\\before_tri.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "alpha beta gamma")],
        )
        assert apply_migrations(conn, steps) == SCHEMA_VERSION
        assert _trigram_rowids(conn, "gam") == [_page_id(conn, file_id)]
    finally:
        conn.close()


def test_reopening_does_not_index_pages_twice(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    conn = open_migrated_index(db_path)
    try:
        add_file(
            conn,
            Path("D:\\Tai lieu\\tri_once.pdf"),
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "alpha beta gamma")],
        )
    finally:
        conn.close()
    reopened = open_migrated_index(db_path)
    try:
        assert len(_trigram_rowids(reopened, "gam")) == 1
    finally:
        reopened.close()
