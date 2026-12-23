"""The field pass (M15-T07): limits, logs, an empty registry, a second connection and status.

Split from test_field_pass.py to keep each test file short. Fake readers and synthetic rows only.
"""

from __future__ import annotations

import logging
import sqlite3
from pathlib import Path

import pytest

from docsearch.domain.enums import TextSource
from docsearch.fields.base import DocumentReaderRegistry, PageText
from docsearch.index.field_pass_queries import first_pages
from docsearch.index.migrate import open_migrated_index
from docsearch.services import field_pass_file
from docsearch.services.field_pass import MAX_PAGES, FieldPass, FieldPassCounts
from docsearch.services.status import StatusService
from tests.unit.services._field_seed import (
    BrokenFor,
    FakeReader,
    add_file,
    connect_to,
    open_db,
    read_note,
    run_pass,
)


def test_many_long_files_give_at_most_max_pages_and_one_file_at_a_time(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    pages = [f"Page {number} of a long synthetic document" for number in range(1, 61)]
    conn.execute("BEGIN")
    for index in range(1000):
        add_file(conn, f"long-{index}.pdf", pages)
    conn.execute("COMMIT")
    sizes: list[int] = []

    def probe(
        conn_: sqlite3.Connection, file_id: int, limit: int
    ) -> tuple[tuple[PageText, TextSource], ...]:
        found = first_pages(conn_, file_id, limit)
        sizes.append(len(found))
        return found

    monkeypatch.setattr(field_pass_file, "first_pages", probe)
    reader = FakeReader()

    counts = run_pass(db, reader)

    assert counts.read == 1000
    assert len(sizes) == 1000
    assert max(sizes) == MAX_PAGES
    assert set(reader.page_counts) == {MAX_PAGES}


def test_a_failing_reader_logs_its_class_name_and_no_page_text(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "secret.pdf", ["SYNTHETIC SECRET PAGE TEXT"])
    caplog.set_level(logging.INFO)

    run_pass(db, FakeReader(fail=ValueError("SYNTHETIC SECRET PAGE TEXT")))

    assert "ValueError" in caplog.text
    assert f"file {file_id}" in caplog.text
    assert "SYNTHETIC" not in caplog.text


def test_empty_registry_reads_nothing_and_writes_no_note(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "a.pdf", ["Contract a"])
    field_pass = FieldPass(connect_to(db), DocumentReaderRegistry())

    assert field_pass.enabled is False
    assert field_pass.run() == FieldPassCounts()
    assert read_note(conn, file_id) is None


def test_a_search_on_a_second_connection_works_while_the_pass_runs(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    add_file(conn, "a.pdf", ["Contract a", "page two"])
    seen: list[int] = []

    def search_meanwhile() -> None:
        other = sqlite3.connect(str(db), timeout=5)
        try:
            seen.append(int(str(other.execute("SELECT COUNT(*) FROM pages").fetchone()[0])))
        finally:
            other.close()

    reader = FakeReader()
    reader.on_read = search_meanwhile
    run_pass(db, reader)

    assert seen == [2]


def _status(db: Path, registry: DocumentReaderRegistry | None) -> StatusService:
    """A status service on this test index only (never the default index of the PC)."""
    return StatusService(connect_to(db), exists=lambda: True, readers=registry)


def test_status_counts_waiting_and_failed_files_and_is_zero_without_a_reader(
    tmp_path: Path,
) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    add_file(conn, "a.pdf", ["Broken contract"])
    add_file(conn, "b.pdf", ["Contract b"])
    registry = DocumentReaderRegistry([BrokenFor()])
    waiting = _status(db, registry).snapshot()
    unread_without_reader = _status(db, None).snapshot()

    run_pass(db, BrokenFor())
    after = _status(db, registry).snapshot()

    assert (waiting.fields_waiting, waiting.fields_failed) == (2, 0)
    assert (unread_without_reader.fields_waiting, unread_without_reader.fields_failed) == (0, 0)
    assert (after.fields_waiting, after.fields_failed) == (0, 1)
