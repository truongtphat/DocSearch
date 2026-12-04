# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Integration tests for indexing pass 1 (M2-T08) on real synthetic PDFs and folders.

Each test runs ``IndexingService`` against a temporary index and a temporary root, then reads
the result back through the repositories. Documents are generated here; none is real.
"""

from __future__ import annotations

import shutil
import unicodedata
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileState
from docsearch.index.repositories import PageRepository, RemovedFileRepository
from tests.integration.indexing_support import (
    CONTRACT_TEXT,
    DAY,
    INVOICE_TEXT,
    T0,
    Clock,
    ScriptedExtractor,
    SimulatedCrashError,
    bump_mtime,
    failure_of,
    file_row,
    hash_of,
    opened,
    page_texts,
    page_tokens,
    record_id,
    run_once,
    run_row_finished,
    write_pdf,
    write_scanned_pdf,
)


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


def test_full_run_indexes_nested_files_and_writes_run_row(root: Path, db: Path) -> None:
    contract = root / "Hóa đơn" / "contract.pdf"
    write_pdf(contract, [CONTRACT_TEXT, "Trang hai"])
    write_pdf(root / "invoice.pdf", [INVOICE_TEXT])

    summary = run_once(root, db)

    assert (summary.new, summary.changed, summary.failed) == (2, 0, 0)
    record = file_row(db, contract)
    assert record is not None
    assert record.state is FileState.COMPLETE
    assert record.page_count == 2
    texts = page_texts(db, contract)
    assert texts[0] == unicodedata.normalize("NFC", CONTRACT_TEXT)
    with opened(db) as conn:
        pages = list(PageRepository(conn).iter_pages(record_id(record)))
    assert pages[0].text_search.startswith("hop dong mua ban so 12")
    assert len(pages[0].text_search) == len(pages[0].text_original)
    assert "amt1500000" in page_tokens(db, root / "invoice.pdf")
    assert run_row_finished(db, 1)


def test_incremental_run_skips_unchanged_touches_and_reindexes_changed(
    root: Path, db: Path
) -> None:
    path = root / "report.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db)

    unchanged = run_once(root, db)
    bump_mtime(path)
    touched = run_once(root, db)
    write_pdf(path, ["Bao cao quy bay moi"])
    changed = run_once(root, db)

    assert (unchanged.new, unchanged.changed, unchanged.touched) == (0, 0, 0)
    assert (touched.touched, touched.changed, touched.new) == (1, 0, 0)
    assert (changed.changed, changed.new) == (1, 0)
    assert page_texts(db, path) == ["Bao cao quy bay moi"]


def test_move_reuses_stored_text_without_extraction(root: Path, db: Path) -> None:
    old = root / "a" / "invoice.pdf"
    new = root / "b" / "invoice.pdf"
    write_pdf(old, [INVOICE_TEXT])
    run_once(root, db)
    texts_before = page_texts(db, old)
    spy = ScriptedExtractor()
    new.parent.mkdir(parents=True)
    shutil.move(str(old), str(new))

    summary = run_once(root, db, extractor=spy)

    assert (summary.moved, summary.new) == (1, 0)
    assert spy.calls == 0
    assert page_texts(db, new) == texts_before
    assert file_row(db, old) is None


def test_file_back_within_30_days_reuses_removed_text(root: Path, db: Path, tmp_path: Path) -> None:
    path = root / "invoice.pdf"
    backup = tmp_path / "backup.pdf"
    write_pdf(path, [INVOICE_TEXT])
    shutil.copy2(path, backup)
    run_once(root, db)
    path.unlink()
    run_once(root, db)
    spy = ScriptedExtractor()
    shutil.copy2(backup, path)

    summary = run_once(root, db, extractor=spy)

    assert summary.moved == 1
    assert spy.calls == 0
    assert page_texts(db, path) == [INVOICE_TEXT]


def test_deleted_file_keeps_text_in_removed_files_then_row_goes(root: Path, db: Path) -> None:
    path = root / "invoice.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db)
    digest = hash_of(db, path)
    path.unlink()

    summary = run_once(root, db)

    assert summary.deleted == 1
    assert file_row(db, path) is None
    with opened(db) as conn:
        kept = RemovedFileRepository(conn).find_latest_by_hash(digest)
    assert kept is not None
    assert [page.text_original for page in kept.pages] == [INVOICE_TEXT]


def test_removed_text_is_purged_after_thirty_days(root: Path, db: Path) -> None:
    clock = Clock(T0)
    path = root / "invoice.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db, clock=clock)
    digest = hash_of(db, path)
    path.unlink()
    clock.now = T0 + DAY
    run_once(root, db, clock=clock)
    clock.now = T0 + 32 * DAY

    run_once(root, db, clock=clock)

    with opened(db) as conn:
        assert RemovedFileRepository(conn).find_latest_by_hash(digest) is None


def test_unreadable_files_are_recorded_with_reason_and_no_text(root: Path, db: Path) -> None:
    fake = root / "fake.pdf"
    fake.write_bytes(b"<html>secret wording</html>")
    legacy = root / "old.doc"
    legacy.write_bytes(bytes.fromhex("D0CF11E0A1B11AE1") + bytes(504))

    summary = run_once(root, db)

    assert (summary.failed, summary.new) == (2, 0)
    fake_failure = failure_of(db, fake)
    assert fake_failure.reason is FailureReason.FAKE_EXTENSION
    assert fake_failure.detail is not None and "secret" not in fake_failure.detail
    assert failure_of(db, legacy).reason is FailureReason.UNSUPPORTED


def test_failed_content_marks_row_failed_and_keeps_no_pages(root: Path, db: Path) -> None:
    path = root / "good.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db)
    path.write_bytes(b"%PDF-1.4 truncated garbage")

    summary = run_once(root, db)

    assert summary.failed == 1
    record = file_row(db, path)
    assert record is not None
    assert record.state is FileState.FAILED
    assert page_texts(db, path) == []


def test_crash_mid_file_leaves_no_half_indexed_file(root: Path, db: Path) -> None:
    path = root / "two_pages.pdf"
    write_pdf(path, [CONTRACT_TEXT, "page two"])

    def crash(_: Path) -> None:
        raise SimulatedCrashError("process killed")

    with pytest.raises(SimulatedCrashError):
        run_once(root, db, extractor=ScriptedExtractor(crash))

    assert file_row(db, path) is None
    assert run_row_finished(db, 1) is False
    run_once(root, db)
    assert len(page_texts(db, path)) == 2


def test_crash_while_replacing_keeps_previous_version(root: Path, db: Path) -> None:
    path = root / "invoice.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db)
    write_pdf(path, ["Phien ban moi", "trang hai"])

    def crash(_: Path) -> None:
        raise SimulatedCrashError("process killed")

    with pytest.raises(SimulatedCrashError):
        run_once(root, db, extractor=ScriptedExtractor(crash))

    assert page_texts(db, path) == [INVOICE_TEXT]
    record = file_row(db, path)
    assert record is not None and record.state is FileState.COMPLETE


def test_unexpected_error_mid_file_records_failure_without_new_pages(root: Path, db: Path) -> None:
    path = root / "invoice.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db)
    write_pdf(path, ["Phien ban moi", "trang hai"])

    def broken(_: Path) -> None:
        raise RuntimeError("extractor bug")

    summary = run_once(root, db, extractor=ScriptedExtractor(broken))

    assert summary.failed == 1
    assert failure_of(db, path).reason is FailureReason.INTERNAL_ERROR
    assert page_texts(db, path) == []


def test_file_changed_while_reading_is_retried_on_next_run(root: Path, db: Path) -> None:
    path = root / "two_pages.pdf"
    write_pdf(path, [CONTRACT_TEXT, "page two"])

    summary = run_once(root, db, extractor=ScriptedExtractor(bump_mtime))

    assert summary.failed == 1
    assert failure_of(db, path).reason is FailureReason.CHANGED_WHILE_READING
    assert file_row(db, path) is None
    retry = run_once(root, db)
    assert retry.new == 1
    assert len(page_texts(db, path)) == 2


def test_offline_root_marks_files_offline_and_deletes_nothing(root: Path, db: Path) -> None:
    path = root / "invoice.pdf"
    write_pdf(path, [INVOICE_TEXT])
    run_once(root, db)
    away = root.with_name("source_away")
    root.rename(away)

    offline = run_once(root, db)

    assert offline.deleted == 0
    record = file_row(db, path)
    assert record is not None and record.state is FileState.OFFLINE
    assert page_texts(db, path) == [INVOICE_TEXT]

    away.rename(root)
    back = run_once(root, db)

    assert (back.deleted, back.new) == (0, 0)
    restored = file_row(db, path)
    assert restored is not None and restored.state is FileState.COMPLETE


def test_scanned_pdf_is_queued_as_ocr_pending_without_pages(root: Path, db: Path) -> None:
    path = root / "scan.pdf"
    write_scanned_pdf(path)

    run_once(root, db)

    record = file_row(db, path)
    assert record is not None
    assert record.state is FileState.OCR_PENDING
    assert page_texts(db, path) == []
