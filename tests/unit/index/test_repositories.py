"""Behaviour tests for the repositories: domain objects in, domain objects out, real SQL."""

from __future__ import annotations

import sqlite3
import unicodedata
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind, TextSource
from docsearch.domain.models import (
    FileRecord,
    PageRecord,
    RemovedFileRecord,
    RunSummary,
)
from docsearch.index.bookkeeping import FailureRepository, RunRepository
from docsearch.index.db import IndexDatabaseError
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, PageRepository, RemovedFileRepository

ROOT = Path("D:/Synthetic/Docs")
NOW = datetime(2026, 3, 15, 8, 30, 0, 123456, tzinfo=UTC)
CONTRACT_NFC = "Hợp đồng số 12/2024"


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_migrated_index(tmp_path / "index.db")
    try:
        yield db
    finally:
        db.close()


def _file(
    name: str = "contract.pdf",
    *,
    state: FileState = FileState.PENDING,
    hash_value: str | None = None,
    page_count: int | None = None,
) -> FileRecord:
    return FileRecord(
        path=ROOT / name,
        size=1024,
        mtime_ns=1_700_000_000_000_000_000,
        kind=FileKind.PDF,
        state=state,
        hash=hash_value,
        page_count=page_count,
    )


def _page(
    number: int,
    text: str = CONTRACT_NFC,
    *,
    text_search: str | None = None,
    extra_tokens: str = "",
    source: TextSource = TextSource.TEXT,
    ocr_confidence: float | None = None,
) -> PageRecord:
    return PageRecord(
        number=number,
        text_original=text,
        text_search=text if text_search is None else text_search,
        source=source,
        extra_tokens=extra_tokens,
        ocr_confidence=ocr_confidence,
    )


def _fts_count(conn: sqlite3.Connection, word: str) -> int:
    row = conn.execute("SELECT COUNT(*) FROM pages_fts WHERE pages_fts MATCH ?", (word,)).fetchone()
    return int(row[0])


# --- files -----------------------------------------------------------------------------


def test_ensure_root_returns_the_same_id_for_the_same_path(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    first = files.ensure_root(ROOT)
    assert files.ensure_root(ROOT) == first
    assert files.ensure_root(ROOT / "other") != first


def test_add_returns_record_with_id_and_round_trips(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(ROOT)
    stored = files.add(root_id, _file(hash_value="abc", page_count=3, state=FileState.TEXT_DONE))
    assert stored.id is not None
    loaded = files.get_by_path(ROOT / "contract.pdf")
    assert loaded == stored


def test_add_keeps_vietnamese_file_name_exactly(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(ROOT)
    nfd_name = unicodedata.normalize("NFD", "Hợp đồng.pdf")
    files.add(root_id, _file(nfd_name))
    loaded = files.get_by_path(ROOT / nfd_name)
    assert loaded is not None
    assert loaded.path.name == nfd_name
    assert files.get_by_path(ROOT / unicodedata.normalize("NFC", nfd_name)) is None


def test_get_by_path_returns_none_for_unknown_path(conn: sqlite3.Connection) -> None:
    assert FileRepository(conn).get_by_path(ROOT / "missing.pdf") is None


def test_add_duplicate_path_raises_index_error(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(ROOT)
    files.add(root_id, _file())
    with pytest.raises(IndexDatabaseError):
        files.add(root_id, _file())


def test_add_with_unknown_root_raises_index_error(conn: sqlite3.Connection) -> None:
    with pytest.raises(IndexDatabaseError):
        FileRepository(conn).add(999, _file())


def test_update_overwrites_metadata_and_sets_indexed_at(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    stored = files.add(files.ensure_root(ROOT), _file())
    changed = FileRecord(
        path=stored.path,
        size=2048,
        mtime_ns=5,
        kind=FileKind.DOCX,
        state=FileState.COMPLETE,
        hash="hhh",
        page_count=2,
        id=stored.id,
    )
    files.update(changed, indexed_at=NOW)
    assert files.get_by_path(stored.path) == changed
    row = conn.execute("SELECT indexed_at FROM files WHERE id = ?", (stored.id,)).fetchone()
    assert row[0] == NOW.isoformat(timespec="microseconds")


def test_update_without_indexed_at_keeps_previous_value(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    stored = files.add(files.ensure_root(ROOT), _file())
    files.update(stored, indexed_at=NOW)
    files.update(stored)
    row = conn.execute("SELECT indexed_at FROM files WHERE id = ?", (stored.id,)).fetchone()
    assert row[0] == NOW.isoformat(timespec="microseconds")


def test_update_needs_an_id(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="database id"):
        FileRepository(conn).update(_file())


def test_update_of_unknown_id_raises_index_error(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    stored = files.add(files.ensure_root(ROOT), _file())
    ghost = FileRecord(path=stored.path, size=1, mtime_ns=1, kind=FileKind.PDF, id=999)
    with pytest.raises(IndexDatabaseError):
        files.update(ghost)


def test_iter_by_root_streams_all_files_in_batches(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(ROOT)
    other_root = files.ensure_root(ROOT / "elsewhere")
    for number in range(25):
        files.add(root_id, _file(f"doc-{number:02d}.pdf"))
    files.add(other_root, _file("other.pdf"))
    names = [record.path.name for record in files.iter_by_root(root_id, batch_size=10)]
    assert names == [f"doc-{number:02d}.pdf" for number in range(25)]


def test_iter_by_root_allows_updates_while_iterating(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(ROOT)
    for number in range(7):
        files.add(root_id, _file(f"doc-{number}.pdf"))
    seen = 0
    for record in files.iter_by_root(root_id, batch_size=3):
        files.update(
            FileRecord(
                path=record.path,
                size=record.size,
                mtime_ns=record.mtime_ns,
                kind=record.kind,
                state=FileState.OFFLINE,
                id=record.id,
            )
        )
        seen += 1
    assert seen == 7
    states = conn.execute("SELECT DISTINCT state FROM files").fetchall()
    assert [str(row[0]) for row in states] == ["offline"]


def test_iter_by_root_rejects_bad_batch_size(conn: sqlite3.Connection) -> None:
    with pytest.raises(ValueError, match="batch_size"):
        list(FileRepository(conn).iter_by_root(1, batch_size=0))


def test_delete_removes_pages_and_their_search_entries(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    stored = files.add(files.ensure_root(ROOT), _file())
    pages.replace_pages(stored.id or 0, [_page(1, "hóa đơn thuế")])
    assert _fts_count(conn, "hoa") == 1
    files.delete(stored.id or 0)
    assert pages.count_pages(stored.id or 0) == 0
    assert _fts_count(conn, "hoa") == 0
    assert files.get_by_path(stored.path) is None


# --- pages -----------------------------------------------------------------------------


def test_replace_pages_inserts_and_returns_count(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    file_id = files.add(files.ensure_root(ROOT), _file()).id or 0
    inserted = pages.replace_pages(file_id, [_page(1), _page(2, "trang hai")])
    assert inserted == 2
    assert pages.count_pages(file_id) == 2


def test_replace_pages_consumes_a_generator_and_replaces_old_pages(
    conn: sqlite3.Connection,
) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    file_id = files.add(files.ensure_root(ROOT), _file()).id or 0
    pages.replace_pages(file_id, [_page(1, "bản cũ"), _page(2, "bản cũ hai")])
    new_pages = (_page(number, "bản mới") for number in (1, 2, 3))
    assert pages.replace_pages(file_id, new_pages) == 3
    stored = list(pages.iter_pages(file_id))
    assert [page.text_original for page in stored] == ["bản mới"] * 3
    assert _fts_count(conn, "cu") == 0
    assert _fts_count(conn, "moi") == 3


def test_iter_pages_returns_full_records_in_page_order(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    file_id = files.add(files.ensure_root(ROOT), _file()).id or 0
    original = _page(
        2,
        "Tổng cộng 1.500.000 đ",
        text_search="Tong cong 1.500.000 d",
        extra_tokens="amt1500000",
        source=TextSource.OCR,
        ocr_confidence=0.875,
    )
    pages.replace_pages(file_id, [original, _page(1, "trang một")])
    stored = list(pages.iter_pages(file_id))
    assert [page.number for page in stored] == [1, 2]
    assert stored[1].text_original == "Tổng cộng 1.500.000 đ"
    assert stored[1].text_search == "Tong cong 1.500.000 d"
    assert stored[1].extra_tokens == "amt1500000"
    assert stored[1].source is TextSource.OCR
    assert stored[1].ocr_confidence == pytest.approx(0.875)
    assert stored[1].id is not None


def test_pages_keep_nfd_text_exactly(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    file_id = files.add(files.ensure_root(ROOT), _file()).id or 0
    nfd = unicodedata.normalize("NFD", CONTRACT_NFC)
    pages.replace_pages(file_id, [_page(1, nfd)])
    assert next(pages.iter_pages(file_id)).text_original == nfd


def test_duplicate_page_number_raises_index_error(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    file_id = files.add(files.ensure_root(ROOT), _file()).id or 0
    with pytest.raises(IndexDatabaseError):
        pages.replace_pages(file_id, [_page(1), _page(1)])


def test_page_text_is_searchable_without_accents(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    pages = PageRepository(conn)
    file_id = files.add(files.ensure_root(ROOT), _file()).id or 0
    pages.replace_pages(file_id, [_page(1, "đơn giá", text_search="don gia")])
    assert _fts_count(conn, "don") == 1


# --- removed files ---------------------------------------------------------------------


def test_removed_file_round_trips_pages(conn: sqlite3.Connection) -> None:
    removed = RemovedFileRepository(conn)
    pages = (
        _page(1, "Hợp đồng"),
        _page(
            2,
            "Tổng 1.500.000 đ",
            text_search="Tong 1.500.000 d",
            extra_tokens="amt1500000",
            source=TextSource.OCR,
            ocr_confidence=0.5,
        ),
    )
    stored = removed.add(RemovedFileRecord(hash="h1", pages=pages, removed_at=NOW))
    loaded = removed.find_latest_by_hash("h1")
    assert stored.id is not None
    assert loaded == RemovedFileRecord(hash="h1", pages=pages, removed_at=NOW, id=stored.id)


def test_find_latest_by_hash_returns_the_newest_copy(conn: sqlite3.Connection) -> None:
    removed = RemovedFileRepository(conn)
    older = RemovedFileRecord(hash="same", pages=(_page(1, "cũ"),), removed_at=NOW)
    newer = RemovedFileRecord(
        hash="same", pages=(_page(1, "mới"),), removed_at=NOW + timedelta(days=1)
    )
    removed.add(newer)
    removed.add(older)
    loaded = removed.find_latest_by_hash("same")
    assert loaded is not None
    assert loaded.pages[0].text_original == "mới"


def test_find_latest_by_hash_returns_none_when_absent(conn: sqlite3.Connection) -> None:
    assert RemovedFileRepository(conn).find_latest_by_hash("nothing") is None


def test_purge_before_deletes_only_older_records(conn: sqlite3.Connection) -> None:
    removed = RemovedFileRepository(conn)
    removed.add(RemovedFileRecord(hash="old", pages=(), removed_at=NOW - timedelta(days=40)))
    removed.add(RemovedFileRecord(hash="new", pages=(), removed_at=NOW - timedelta(days=5)))
    assert removed.purge_before(NOW - timedelta(days=30)) == 1
    assert removed.find_latest_by_hash("old") is None
    assert removed.find_latest_by_hash("new") is not None


def test_removed_file_rejects_naive_timestamps(conn: sqlite3.Connection) -> None:
    naive = datetime(2026, 1, 1)
    with pytest.raises(ValueError, match="timezone-aware"):
        RemovedFileRepository(conn).add(RemovedFileRecord(hash="x", pages=(), removed_at=naive))


# --- failures --------------------------------------------------------------------------


def test_record_failure_then_get_it(conn: sqlite3.Connection) -> None:
    failures = FailureRepository(conn)
    path = ROOT / "locked.pdf"
    failures.record(path, FailureReason.LOCKED, NOW, detail="sharing violation")
    loaded = failures.get(path)
    assert loaded is not None
    assert loaded.reason is FailureReason.LOCKED
    assert loaded.first_seen == NOW
    assert loaded.last_seen == NOW
    assert loaded.detail == "sharing violation"
    assert loaded.retry_count == 0


def test_repeated_failure_keeps_first_seen_and_counts_retries(conn: sqlite3.Connection) -> None:
    failures = FailureRepository(conn)
    path = ROOT / "broken.pdf"
    failures.record(path, FailureReason.CORRUPT, NOW)
    later = NOW + timedelta(hours=2)
    failures.record(path, FailureReason.ENCRYPTED, later, detail="password")
    loaded = failures.get(path)
    assert loaded is not None
    assert loaded.reason is FailureReason.ENCRYPTED
    assert loaded.first_seen == NOW
    assert loaded.last_seen == later
    assert loaded.retry_count == 1


def test_failure_round_trips_a_windows_path_with_vietnamese_name(conn: sqlite3.Connection) -> None:
    failures = FailureRepository(conn)
    path = ROOT / unicodedata.normalize("NFD", "Báo cáo.docx")
    failures.record(path, FailureReason.UNSUPPORTED, NOW)
    loaded = failures.get(path)
    assert loaded is not None
    assert loaded.path == path


def test_clear_removes_failure_and_reports_it(conn: sqlite3.Connection) -> None:
    failures = FailureRepository(conn)
    path = ROOT / "fixed.pdf"
    failures.record(path, FailureReason.CORRUPT, NOW)
    assert failures.clear(path) is True
    assert failures.get(path) is None
    assert failures.clear(path) is False


def test_failure_keeps_file_id_when_given(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    stored = files.add(files.ensure_root(ROOT), _file("scan.pdf"))
    failures = FailureRepository(conn)
    failures.record(stored.path, FailureReason.OCR_FAILED, NOW, file_id=stored.id)
    loaded = failures.get(stored.path)
    assert loaded is not None
    assert loaded.file_id == stored.id


def test_failure_rows_are_removed_with_their_file(conn: sqlite3.Connection) -> None:
    files = FileRepository(conn)
    stored = files.add(files.ensure_root(ROOT), _file("scan.pdf"))
    FailureRepository(conn).record(stored.path, FailureReason.OCR_FAILED, NOW, file_id=stored.id)
    files.delete(stored.id or 0)
    assert FailureRepository(conn).get(stored.path) is None


# --- runs ------------------------------------------------------------------------------


def test_run_start_then_finish_round_trips_counters(conn: sqlite3.Connection) -> None:
    runs = RunRepository(conn)
    run_id = runs.start(RunKind.MANUAL, NOW)
    assert runs.get(run_id) == RunSummary(kind=RunKind.MANUAL, started=NOW)
    summary = RunSummary(
        kind=RunKind.MANUAL,
        started=NOW,
        finished=NOW + timedelta(minutes=3),
        new=4,
        changed=2,
        deleted=1,
        moved=1,
        failed=3,
    )
    runs.finish(run_id, summary)
    loaded = runs.get(run_id)
    assert loaded == RunSummary(
        kind=RunKind.MANUAL,
        started=NOW,
        finished=NOW + timedelta(minutes=3),
        new=4,
        changed=2,
        deleted=1,
        moved=1,
        failed=3,
    )


def test_finish_requires_an_end_time(conn: sqlite3.Connection) -> None:
    runs = RunRepository(conn)
    run_id = runs.start(RunKind.WATCH, NOW)
    with pytest.raises(ValueError, match="end time"):
        runs.finish(run_id, RunSummary(kind=RunKind.WATCH, started=NOW))


def test_finish_unknown_run_raises_index_error(conn: sqlite3.Connection) -> None:
    summary = RunSummary(kind=RunKind.NIGHTLY, started=NOW, finished=NOW)
    with pytest.raises(IndexDatabaseError):
        RunRepository(conn).finish(999, summary)


def test_get_unknown_run_returns_none(conn: sqlite3.Connection) -> None:
    assert RunRepository(conn).get(999) is None
