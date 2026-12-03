"""Behaviour tests for the initial schema: constraints, FTS5 triggers and text round trips."""

from __future__ import annotations

import sqlite3
import unicodedata
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.index.migrate import open_migrated_index

SAMPLE_NFC = "Hợp đồng số 12/2024"


@pytest.fixture
def db(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        yield conn
    finally:
        conn.close()


def _root_id(conn: sqlite3.Connection, path: str = "D:\\Docs") -> int:
    conn.execute("INSERT OR IGNORE INTO roots (path) VALUES (?)", (path,))
    row = conn.execute("SELECT id FROM roots WHERE path = ?", (path,)).fetchone()
    return int(row[0])


def _add_file(conn: sqlite3.Connection, path: str = "D:\\Docs\\a.pdf") -> int:
    root_id = _root_id(conn)
    cur = conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) "
        "VALUES (?, ?, 10, 20, 'pdf', 'pending')",
        (root_id, path),
    )
    return int(cur.lastrowid or 0)


def _add_page(
    conn: sqlite3.Connection,
    file_id: int,
    number: int,
    text_original: str,
    *,
    text_search: str | None = None,
    extra_tokens: str = "",
) -> int:
    cur = conn.execute(
        "INSERT INTO pages (file_id, number, text_original, text_search, extra_tokens, source) "
        "VALUES (?, ?, ?, ?, ?, 'text')",
        (file_id, number, text_original, text_search or text_original, extra_tokens),
    )
    return int(cur.lastrowid or 0)


def _fts_hits(conn: sqlite3.Connection, table: str, query: str) -> list[int]:
    rows = conn.execute(
        f"SELECT rowid FROM {table} WHERE {table} MATCH ? ORDER BY rowid", (query,)
    ).fetchall()
    return [int(row[0]) for row in rows]


def test_every_table_in_architecture_section_4_exists(db: sqlite3.Connection) -> None:
    names = {
        str(row[0])
        for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    }
    assert {"roots", "files", "pages", "pages_fts", "pages_exact"} <= names
    assert {"removed_files", "failures", "runs"} <= names


def test_deleting_a_file_cascades_to_its_pages(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    _add_page(db, file_id, 1, "trang một")
    db.execute("DELETE FROM files WHERE id = ?", (file_id,))
    assert db.execute("SELECT COUNT(*) FROM pages").fetchone()[0] == 0


def test_duplicate_page_number_per_file_is_rejected(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    _add_page(db, file_id, 1, "first")
    with pytest.raises(sqlite3.IntegrityError):
        _add_page(db, file_id, 1, "second")


def test_page_for_unknown_file_is_rejected(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        _add_page(db, 9999, 1, "orphan")


def test_file_for_unknown_root_is_rejected(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) "
            "VALUES (999, 'D:\\x.pdf', 1, 1, 'pdf', 'pending')"
        )


def test_root_online_flag_accepts_only_zero_or_one(db: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO roots (path, online) VALUES ('D:\\Docs', 2)")


def test_fts_trigger_indexes_inserted_page(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    page_id = _add_page(db, file_id, 1, SAMPLE_NFC, text_search="hop dong so 12 2024")
    assert _fts_hits(db, "pages_fts", "dong") == [page_id]


def test_fts_matches_finance_tokens_in_extra_tokens(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    page_id = _add_page(db, file_id, 1, "Tổng cộng 1.500.000 đ", extra_tokens="amt1500000")
    assert _fts_hits(db, "pages_fts", "amt1500000") == [page_id]


def test_fts_update_trigger_replaces_old_terms(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    page_id = _add_page(db, file_id, 1, "old wording", text_search="old wording")
    db.execute(
        "UPDATE pages SET text_original = 'new wording', text_search = 'new wording' WHERE id = ?",
        (page_id,),
    )
    assert _fts_hits(db, "pages_fts", "old") == []
    assert _fts_hits(db, "pages_fts", "wording") == [page_id]
    assert _fts_hits(db, "pages_exact", "old") == []
    assert _fts_hits(db, "pages_exact", "wording") == [page_id]


def test_fts_delete_trigger_removes_terms(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    page_id = _add_page(db, file_id, 1, "bien ban nghiem thu")
    db.execute("DELETE FROM pages WHERE id = ?", (page_id,))
    assert _fts_hits(db, "pages_fts", "nghiem") == []
    assert _fts_hits(db, "pages_exact", "nghiem") == []


def test_pages_exact_keeps_diacritics(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    page_id = _add_page(db, file_id, 1, SAMPLE_NFC)
    assert _fts_hits(db, "pages_exact", "hợp") == [page_id]
    assert _fts_hits(db, "pages_exact", "hop") == []


def test_pages_fts_ignores_diacritics_in_search_text(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    # The normalizer (M2-T03) writes text_search without diacritics; the FTS table
    # then matches the plain spelling.
    page_id = _add_page(db, file_id, 1, SAMPLE_NFC, text_search="hop dong so 12 2024")
    assert _fts_hits(db, "pages_fts", "hop") == [page_id]


def test_nfd_text_is_stored_byte_for_byte(db: sqlite3.Connection) -> None:
    # The database must not silently rewrite text; NFC conversion happens in the
    # repository layer (M2-T02), so NFD input is kept as given.
    nfd = unicodedata.normalize("NFD", SAMPLE_NFC)
    file_id = _add_file(db)
    _add_page(db, file_id, 1, nfd)
    stored = db.execute("SELECT text_original FROM pages").fetchone()[0]
    assert stored == nfd
    assert stored != SAMPLE_NFC


def test_windows_and_long_paths_round_trip(db: sqlite3.Connection) -> None:
    long_path = "\\\\?\\D:\\" + "\\".join(["thư-mục-" + "x" * 40] * 6) + "\\báo cáo.docx"
    file_id = _add_file(db, long_path)
    stored = db.execute("SELECT path FROM files WHERE id = ?", (file_id,)).fetchone()[0]
    assert stored == long_path


def test_failures_and_runs_accept_expected_columns(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    db.execute(
        "INSERT INTO failures (file_id, path, reason, detail, first_seen, last_seen) "
        "VALUES (?, 'D:\\Docs\\a.pdf', 'ENCRYPTED', 'code only', 't1', 't2')",
        (file_id,),
    )
    db.execute("INSERT INTO runs (kind, started) VALUES ('manual', '2026-12-03T00:00:00Z')")
    db.execute("INSERT INTO removed_files (hash, pages, removed_at) VALUES ('h', x'00', 't')")
    assert db.execute("SELECT retry_count FROM failures").fetchone()[0] == 0
    assert db.execute("SELECT new FROM runs").fetchone()[0] == 0
    assert db.execute("SELECT COUNT(*) FROM removed_files").fetchone()[0] == 1


def test_fts_indexes_pass_integrity_check(db: sqlite3.Connection) -> None:
    file_id = _add_file(db)
    first = _add_page(db, file_id, 1, SAMPLE_NFC, text_search="hop dong so 12 2024")
    _add_page(db, file_id, 2, "phụ lục", text_search="phu luc")
    db.execute("DELETE FROM pages WHERE id = ?", (first,))
    db.execute("INSERT INTO pages_fts(pages_fts) VALUES ('integrity-check')")
    db.execute("INSERT INTO pages_exact(pages_exact) VALUES ('integrity-check')")
