"""The field pass (M15-T07): what is read, when, and what is kept. Fake readers, synthetic rows."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from docsearch.domain.document_fields import DocumentType, RecordSource
from docsearch.domain.enums import FileState
from docsearch.fields.base import RULES_VERSION
from docsearch.index.control import (
    DAEMON_KEY,
    add_pending_removal,
    clear_pending_removal,
    write_control,
)
from docsearch.index.field_answers import FieldAnswerRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.control import OcrControl, OcrRunState
from docsearch.services.daemon_state import STOP_VALUE
from docsearch.services.field_pass import FieldPassCounts, stop_or_paused
from tests.unit.services._field_seed import (
    BrokenFor,
    FakeReader,
    add_file,
    answer_count,
    connect_to,
    open_db,
    put_answer,
    read_note,
    record_count,
    record_hash,
    remove_file,
    run_pass,
    set_hash,
)


def test_finished_files_get_records_from_their_stored_text(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    pdf = add_file(conn, "a.pdf", ["Contract A", "second page"])
    word = add_file(conn, "b.docx", ["Contract B"], kind="docx")
    reader = FakeReader()

    counts = run_pass(db, reader)

    assert counts == FieldPassCounts(read=2, records=2, failed=0)
    assert reader.texts == ["Contract A", "Contract B"]
    assert reader.sources == [RecordSource.TEXT, RecordSource.WORD]
    assert record_hash(conn, pdf) == "hash-a.pdf"
    assert read_note(conn, word) == ("record", None, RULES_VERSION)


def test_scanned_first_pages_give_the_scan_source(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    add_file(conn, "scan.pdf", ["Contract", "Scanned"], ocr_pages=[2])
    reader = FakeReader()

    run_pass(db, reader)

    assert reader.sources == [RecordSource.SCAN]


def test_kinds_without_a_reader_are_noted_none_without_asking_one(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    sheet = add_file(conn, "sheet.xlsx", ["Contract in a sheet"], kind="xlsx")
    reader = FakeReader()

    counts = run_pass(db, reader)

    assert counts == FieldPassCounts(read=1, records=0, failed=0)
    assert reader.texts == []  # the spreadsheet never reached a reader
    assert read_note(conn, sheet) == ("none", None, RULES_VERSION)
    assert record_count(conn) == 0


def test_a_document_no_reader_claims_is_noted_none(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    refused = add_file(conn, "refused.pdf", ["Contract refused"])

    counts = run_pass(db, FakeReader(claim=False))

    assert counts == FieldPassCounts(read=1, records=0, failed=0)
    assert read_note(conn, refused) == ("none", None, RULES_VERSION)
    assert record_count(conn) == 0


def test_stop_between_files_then_resume_reads_each_file_once(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    for name in ("a", "b", "c"):
        add_file(conn, f"{name}.pdf", [f"Contract {name}"])
    asked = 0

    def stop_from_second_file() -> bool:
        nonlocal asked
        asked += 1
        return asked > 1

    first = FakeReader()
    stopped = run_pass(db, first, should_stop=stop_from_second_file)
    second = FakeReader()
    rest = run_pass(db, second)

    assert stopped.read == 1
    assert rest.read == 2
    assert first.texts + second.texts == ["Contract a", "Contract b", "Contract c"]


def test_paused_ocr_or_a_daemon_stop_reads_nothing(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "a.pdf", ["Contract a"])
    OcrControl(conn).set_state(OcrRunState.PAUSED)
    reader = FakeReader()
    paused = run_pass(db, reader, should_stop=stop_or_paused(connect_to(db)))
    write_control(conn, DAEMON_KEY, STOP_VALUE)
    OcrControl(conn).set_state(OcrRunState.RUN)
    stopped = run_pass(db, reader, should_stop=stop_or_paused(connect_to(db)))

    assert paused == FieldPassCounts()
    assert stopped == FieldPassCounts()
    assert reader.texts == []
    assert read_note(conn, file_id) is None


def test_changed_hash_is_read_again_and_the_old_record_goes(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "a.pdf", ["Contract a"])
    run_pass(db, FakeReader())
    set_hash(conn, file_id, "hash-new")
    reader = FakeReader()

    counts = run_pass(db, reader)

    assert counts.records == 1
    assert record_count(conn) == 1
    assert record_hash(conn, file_id) == "hash-new"


def test_moved_file_keeps_its_answers(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    old = add_file(conn, "a.pdf", ["Contract a"], content_hash="same")
    run_pass(db, FakeReader())
    put_answer(conn, "same", "Title 1")
    remove_file(conn, old)
    add_file(conn, "moved.pdf", ["Contract a"], content_hash="same")

    run_pass(db, FakeReader())

    assert answer_count(conn) == 1
    assert FieldAnswerRepository(conn).for_hash("same", DocumentType.CONTRACT) != ()


def test_answers_survive_an_offline_folder_and_a_pending_removal(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    add_file(conn, "a.pdf", ["Contract a"])
    add_file(conn, "gone.pdf", ["Contract gone"], state=FileState.OFFLINE.value)
    put_answer(conn, "orphan", "old value")
    run_pass(db, FakeReader())
    assert answer_count(conn) == 1  # an offline file blocks the prune

    conn.execute("UPDATE files SET state = 'complete' WHERE path LIKE '%gone.pdf'")
    add_pending_removal(conn, "Synthetic")
    run_pass(db, FakeReader())
    assert answer_count(conn) == 1  # a pending removal blocks it too

    clear_pending_removal(conn, "Synthetic")
    run_pass(db, FakeReader())
    assert answer_count(conn) == 0  # a complete pass with every folder online prunes


def test_removed_file_loses_record_and_answers_on_a_complete_pass(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "a.pdf", ["Contract a"], content_hash="gone-hash")
    run_pass(db, FakeReader())
    put_answer(conn, "gone-hash", "Title 1")
    remove_file(conn, file_id)

    run_pass(db, FakeReader())

    assert record_count(conn) == 0
    assert answer_count(conn) == 0


def test_raised_rules_version_reads_every_file_once_more(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "a.pdf", ["Contract a"])
    add_file(conn, "b.pdf", ["Contract b"])
    run_pass(db, FakeReader())
    reader = FakeReader()

    first = run_pass(db, reader, rules_version=RULES_VERSION + 1)
    again = run_pass(db, reader, rules_version=RULES_VERSION + 1)

    assert first.read == 2
    assert again.read == 0
    assert read_note(conn, file_id) == ("record", None, RULES_VERSION + 1)


def test_failing_reader_is_recorded_and_not_retried_until_the_file_changes(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    broken = add_file(conn, "broken.pdf", ["Broken contract"])
    good = add_file(conn, "good.pdf", ["Contract good"])
    reader = BrokenFor()

    counts = run_pass(db, reader)
    retried = run_pass(db, reader)
    set_hash(conn, broken, "hash-changed")
    changed = run_pass(db, reader)

    assert counts == FieldPassCounts(read=2, records=1, failed=1)
    assert read_note(conn, broken) == ("failed", "value_error", RULES_VERSION)
    assert read_note(conn, good) == ("record", None, RULES_VERSION)
    assert retried.read == 0
    assert changed.read == 1
    assert _page_count(conn, broken) == 1  # the pages stay: the file is still searchable
    assert _state(conn, broken) == FileState.COMPLETE.value


def _state(conn: sqlite3.Connection, file_id: int) -> str:
    row = conn.execute("SELECT state FROM files WHERE id = ?", (file_id,)).fetchone()
    return str(row[0])


def _page_count(conn: sqlite3.Connection, file_id: int) -> int:
    row = conn.execute("SELECT COUNT(*) FROM pages WHERE file_id = ?", (file_id,)).fetchone()
    return int(str(row[0]))


def test_memory_error_is_not_swallowed(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    add_file(conn, "a.pdf", ["Contract a"])

    with pytest.raises(MemoryError):
        run_pass(db, FakeReader(fail=MemoryError()))
