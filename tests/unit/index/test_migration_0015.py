"""Migration 0015 (M15-T28): invoice side rows, the search keys of invoices, and the cleared reads.

An index from version 14 keeps its invoices, records and answers; the invoices get their
``serial_key`` and ``number_key`` from SQL, and the SQL gives what the Python keys give for odd
values (lower case, inner spaces, tabs, leading zeros). Everything is invented.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Final

from docsearch.index.db import connect
from docsearch.index.invoice_rows import number_key, serial_key
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)

BEFORE_0015: Final = 14
READ_AT: Final = "2026-06-01T09:00:00+00:00"
ODD_SERIALS: Final = (
    "c24taa",
    "C24 TAA",
    "C24\tTAA",
    "C24TAA ",
    "12A",
    "   ",
    "C\n24\r\x0bA",
    "C24\u00a0TAA",  # no-break space, common in PDF text
    "C24\u2007TAA",  # figure space
    "C24\u202fTAA",  # narrow no-break space
)
ODD_NUMBERS: Final = (
    "000",
    "0012",
    "12A",
    "00000032",
    " 0 0 1 ",
    "\t",
    "7\f",
    "0\u00a07",
    " 0\u20077",
    "\u202f12",
)


def _index_names(conn: sqlite3.Connection) -> set[str]:
    return {
        str(row[0]) for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")
    }


def _insert_invoice(conn: sqlite3.Connection, index: int, serial: str, number: str) -> None:
    """One XML invoice of a version 14 index, on a file row of its own."""
    conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) "
        "VALUES (1, ?, 10, 20, 'einvoice', 'complete')",
        (f"Synthetic/inv{index}.xml",),
    )
    file_id = conn.execute("SELECT id FROM files WHERE path = ?", (f"Synthetic/inv{index}.xml",))
    conn.execute(
        "INSERT INTO invoices (file_id, form, serial, number, issue_date, currency, seller_name, "
        "seller_key, buyer_name, buyer_key, total, total_minor, signature_present, kind) "
        "VALUES (?, '1', ?, ?, '2026-01-02', 'VND', 'Seller Co', 'seller co', 'Buyer Co', "
        "'buyer co', '100', 10000, 0, 'original')",
        (int(file_id.fetchone()[0]), serial, number),
    )


def _insert_version_14_data(conn: sqlite3.Connection) -> None:
    conn.execute("INSERT INTO roots (path) VALUES ('Synthetic')")
    conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state, hash) "
        "VALUES (1, 'Synthetic/c.pdf', 10, 20, 'pdf', 'complete', 'hash-old')"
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
    for index, (serial, number) in enumerate(zip(ODD_SERIALS, ODD_NUMBERS, strict=True), 1):
        _insert_invoice(conn, index, serial, number)


def _version_14_index(db_path: Path) -> None:
    conn = connect(db_path)
    try:
        apply_migrations(conn, discover_migrations()[:BEFORE_0015])
        assert current_version(conn) == BEFORE_0015
        _insert_version_14_data(conn)
        conn.commit()
    finally:
        conn.close()


def test_upgrade_keeps_invoices_records_and_answers_and_clears_the_reads(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    _version_14_index(db_path)

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == 15
        assert upgraded.execute("SELECT COUNT(*) FROM invoices").fetchone() == (len(ODD_SERIALS),)
        assert upgraded.execute("SELECT COUNT(*) FROM document_records").fetchone() == (1,)
        assert upgraded.execute("SELECT COUNT(*) FROM field_answers").fetchone() == (1,)
        assert upgraded.execute("SELECT COUNT(*) FROM field_reads").fetchone() == (0,)
        assert upgraded.execute("SELECT COUNT(*) FROM invoice_records").fetchone() == (0,)
    finally:
        upgraded.close()


def test_sql_keys_of_old_invoices_equal_the_python_keys(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    _version_14_index(db_path)

    upgraded = open_migrated_index(db_path)
    try:
        rows = upgraded.execute("SELECT serial, number, serial_key, number_key FROM invoices")
        found = {(str(row[0]), str(row[1])): (row[2], row[3]) for row in rows.fetchall()}
    finally:
        upgraded.close()

    assert len(found) == len(ODD_SERIALS)
    for serial, number in zip(ODD_SERIALS, ODD_NUMBERS, strict=True):
        assert found[(serial, number)] == (serial_key(serial), number_key(number)), (serial, number)
    assert serial_key("   ") is None
    assert number_key("000") == "0"
    assert number_key("0012") == "12"
    assert number_key("12A") == "12A"
    assert serial_key("C24 TAA") == "C24TAA"


def test_new_schema_has_the_side_table_and_the_key_indexes(tmp_path: Path) -> None:
    conn = open_migrated_index(tmp_path / "index.db")
    try:
        columns = {str(row[1]) for row in conn.execute("PRAGMA table_info(invoice_records)")}
        assert {"record_id", "serial_key", "number_key", "seller_tax_key", "settled"} <= columns
        names = _index_names(conn)
        assert {
            "invoices_serial_number",
            "invoices_seller_key",
        } <= names
        assert "invoice_records_seller_tax" not in names  # no plan uses it
    finally:
        conn.close()
