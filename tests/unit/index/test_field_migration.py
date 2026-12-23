"""Migration 0013 (M15-T06): an index from version 12 keeps its files, pages and invoices, and the
field tables exist with their constraints."""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

import pytest

from docsearch.index.db import connect
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)

BEFORE_0013: Final = 12
FIELD_TABLES: Final = {"document_records", "document_fields", "document_parties"}
ANSWER_TABLES: Final = {"field_answers", "field_reads"}


def _insert_before(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO roots (path) VALUES ('Synthetic')")
    conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state, hash) "
        "VALUES (1, 'Synthetic/a.pdf', 10, 20, 'pdf', 'complete', 'hash-old')"
    )
    conn.execute(
        "INSERT INTO pages (file_id, number, text_original, text_search, source) "
        "VALUES (1, 1, 'Synthetic text', 'synthetic text', 'text')"
    )
    conn.execute(
        "INSERT INTO invoices (file_id, form, serial, number, issue_date, currency, seller_name, "
        "seller_key, buyer_name, buyer_key, total, total_minor, signature_present, kind) "
        "VALUES (1, '1', 'C26TAA', '0000001', '2026-03-04', 'VND', 'Seller', 'seller', 'Buyer', "
        "'buyer', '100', 10000, 1, 'original')"
    )


def test_migration_from_version_12_keeps_files_pages_and_invoices(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    assert steps[BEFORE_0013].name == "0013_document_fields.sql"
    before = connect(db_path)
    try:
        apply_migrations(before, steps[:BEFORE_0013])
        assert current_version(before) == BEFORE_0013
        _insert_before(before)
        before.commit()
    finally:
        before.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps)
        for table in ("files", "pages", "invoices"):
            count = upgraded.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
            assert count == (1,), table
        hash_row = upgraded.execute("SELECT hash FROM files").fetchone()
        assert hash_row == ("hash-old",)
    finally:
        upgraded.close()


def test_field_tables_exist_after_migration(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        names = {
            str(row[0])
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
    finally:
        conn.close()
    assert names >= FIELD_TABLES | ANSWER_TABLES


def test_document_fields_keep_their_columns(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        columns = [str(row[1]) for row in conn.execute("PRAGMA table_info(document_fields)")]
    finally:
        conn.close()
    assert columns == [
        "record_id",
        "name",
        "position",
        "raw",
        "value_kind",
        "value",
        "page",
        "level",
        "reasons",
        "span_start",
        "span_end",
        "box_x0",
        "box_y0",
        "box_x1",
        "box_y1",
    ]


def _fresh(tmp_path: Path) -> sqlite3.Connection:
    conn = open_migrated_index(tmp_path / "index.db")
    conn.execute("INSERT INTO roots (path) VALUES ('Synthetic')")
    conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) "
        "VALUES (1, 'Synthetic/a.pdf', 1, 1, 'pdf', 'complete')"
    )
    return conn


_RECORD_SQL = (
    "INSERT INTO document_records (file_id, content_hash, doc_type, source, rules_version) "
    "VALUES (1, 'h', {doc_type!r}, {source!r}, 1)"
)


@pytest.mark.parametrize(
    "sql",
    [
        _RECORD_SQL.format(doc_type="letter", source="text"),
        _RECORD_SQL.format(doc_type="contract", source="pdf"),
        "INSERT INTO field_answers (content_hash, doc_type, name, position, state, answered_at,"
        " read_kind, read_value, value_kind, value) VALUES ('h', 'contract', 'x', 0, 'approved',"
        " 't', 'text', 'a', NULL, NULL)",
        "INSERT INTO field_answers (content_hash, doc_type, name, position, state, answered_at,"
        " read_kind, read_value, value_kind, value) VALUES ('h', 'contract', 'x', 0, 'corrected',"
        " 't', 'text', 'a', NULL, NULL)",
        "INSERT INTO field_reads (file_id, content_hash, rules_version, outcome, read_at)"
        " VALUES (1, 'h', 1, 'maybe', 't')",
    ],
)
def test_enum_checks_refuse_unknown_values(tmp_path: Path, sql: str) -> None:
    conn = _fresh(tmp_path)
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql)
    finally:
        conn.close()


def test_field_row_needs_a_complete_span_and_box(tmp_path: Path) -> None:
    conn = _fresh(tmp_path)
    try:
        conn.execute(_RECORD_SQL.format(doc_type="contract", source="text"))
        base = (
            "INSERT INTO document_fields (record_id, name, position, raw, value_kind, value, "
            "page, level, reasons, span_start, span_end, box_x0, box_y0, box_x1, box_y1) "
            "VALUES (1, 'title', 0, 'r', 'text', 'v', 1, 'sure', '[]', {span}, {box})"
        )
        half_span = base.format(span="0, NULL", box="NULL, NULL, NULL, NULL")
        no_place = base.format(span="NULL, NULL", box="NULL, NULL, NULL, NULL")
        half_box = base.format(span="0, 1", box="0.1, 0.2, NULL, 0.3")
        for sql in (half_span, no_place, half_box):
            with pytest.raises(sqlite3.IntegrityError):
                conn.execute(sql)
    finally:
        conn.close()
