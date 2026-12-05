"""StatusService: the counts behind ``docsearch status`` and the OCR pause/resume (M3-T11)."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest

from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind
from docsearch.domain.models import FileRecord
from docsearch.domain.status import StatusReport
from docsearch.index.control import read_control, write_control
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository
from docsearch.index.search_queries import SqlMatchStore
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.jobs.control import OCR_KEY, OcrRunState
from docsearch.services.status import StatusService
from tests.unit.search._index_seed import ROOT, add_file, local_ns, make_page, open_index
from tests.unit.services._status_seed import (
    FAILURES,
    LAST_RUN_FAILED,
    LAST_RUN_NEW,
    OCR_DONE,
    OCR_FAILED,
    OCR_PAGES,
    OCR_PENDING,
    OCR_RUNNING,
    SEED_ETA_SECONDS,
    SEED_NOW,
    SEED_RATE_PER_MINUTE,
    open_seeded,
)


@pytest.fixture
def index_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "index"
    folder.mkdir()
    open_seeded(folder).close()
    return folder


class _FixedClock:
    """The status clock, set to the seed's moment so the completions are inside the window."""

    def now(self) -> datetime:
        return SEED_NOW


def _service(folder: Path) -> StatusService:
    return StatusService(
        connect=lambda: open_migrated_index(folder / "index.db"),
        exists=(folder / "index.db").is_file,
        clock=_FixedClock(),
    )


def test_missing_index_gives_an_empty_report_without_opening_one() -> None:
    def never_connect() -> IndexConnection:
        raise AssertionError("no index must be opened")

    report = StatusService(connect=never_connect, exists=lambda: False).snapshot()

    assert report == StatusReport(indexed=False)


def test_empty_index_reports_zero_everywhere(tmp_path: Path) -> None:
    folder = tmp_path / "empty"
    folder.mkdir()
    open_migrated_index(folder / "index.db").close()

    report = _service(folder).snapshot()

    assert report.indexed is True
    assert set(report.files_by_state.values()) == {0}
    assert report.ocr.total == 0
    assert report.last_run is None
    assert dict(report.failures_by_reason) == {}


def test_every_file_state_is_counted(index_folder: Path) -> None:
    report = _service(index_folder).snapshot()

    assert report.files_by_state[FileState.COMPLETE] == 2
    for state in FileState:
        if state is not FileState.COMPLETE:
            assert report.files_by_state[state] == 1, state
    assert sum(report.files_by_state.values()) == 2 + len(FileState) - 1


def test_files_by_kind_has_every_kind_and_leaves_out_failed_files(index_folder: Path) -> None:
    report = _service(index_folder).snapshot()

    assert set(report.files_by_kind) == set(FileKind)
    # Seed: one file per state (two complete), so every state but failed is a non-failed file.
    assert report.files_by_kind[FileKind.PDF] == 2 + len(FileState) - 2
    assert report.files_by_kind[FileKind.DOCX] == 0
    assert report.files_by_kind[FileKind.UNKNOWN] == 0
    assert report.pages == 0


def test_missing_index_has_no_kinds_and_no_pages(tmp_path: Path) -> None:
    report = StatusService(
        connect=lambda: open_migrated_index(tmp_path / "index.db"),
        exists=lambda: False,
    ).snapshot()

    assert dict(report.files_by_kind) == {}
    assert report.pages == 0


def test_kinds_and_pages_match_the_search_corpus_counts(tmp_path: Path) -> None:
    folder = tmp_path / "index"
    folder.mkdir()
    conn = open_index(folder)
    try:
        add_file(
            conn,
            ROOT / "a.pdf",
            kind=FileKind.PDF,
            mtime_ns=local_ns(2024, 1, 1),
            pages=[make_page(1, "hop dong"), make_page(2, "phu luc")],
        )
        add_file(
            conn,
            ROOT / "b.docx",
            kind=FileKind.DOCX,
            mtime_ns=local_ns(2024, 1, 2),
            pages=[make_page(1, "ghi chu")],
        )
        add_file(
            conn,
            ROOT / "c.xlsx",
            kind=FileKind.XLSX,
            mtime_ns=local_ns(2024, 1, 3),
            pages=[make_page(1, "bang"), make_page(2, "bang tiep")],
        )
        _add_failed_pdf(conn)
        corpus = SqlMatchStore(conn).corpus_counts()
    finally:
        conn.close()

    report = _service(folder).snapshot()

    assert corpus.pages == 5
    assert corpus.files == 3
    assert report.pages == corpus.pages
    assert sum(report.files_by_kind.values()) == corpus.files
    assert report.files_by_kind[FileKind.PDF] == 1
    assert report.files_by_kind[FileKind.DOCX] == 1
    assert report.files_by_kind[FileKind.XLSX] == 1
    assert report.files_by_kind[FileKind.DOC] == 0


def _add_failed_pdf(conn: IndexConnection) -> None:
    files = FileRepository(conn)
    root_id = files.ensure_root(ROOT)
    with UnitOfWork(conn):
        files.add(
            root_id,
            FileRecord(
                path=ROOT / "broken.pdf",
                size=10,
                mtime_ns=local_ns(2024, 1, 4),
                kind=FileKind.PDF,
                state=FileState.FAILED,
            ),
        )


def test_ocr_counts_come_from_every_job_state(index_folder: Path) -> None:
    ocr = _service(index_folder).snapshot().ocr

    assert ocr.done == OCR_DONE
    assert ocr.running == OCR_RUNNING
    assert ocr.failed == OCR_FAILED
    assert ocr.total == OCR_PAGES
    assert OCR_DONE + OCR_RUNNING + OCR_FAILED + OCR_PENDING == OCR_PAGES
    assert ocr.paused is False


def test_rate_and_eta_come_from_the_completions_in_the_window(index_folder: Path) -> None:
    ocr = _service(index_folder).snapshot().ocr

    assert ocr.done == OCR_DONE
    assert ocr.pages_per_minute == pytest.approx(SEED_RATE_PER_MINUTE)
    assert ocr.eta_seconds == SEED_ETA_SECONDS


def test_failures_are_counted_by_reason(index_folder: Path) -> None:
    failures = _service(index_folder).snapshot().failures_by_reason

    assert failures == FAILURES
    assert failures[FailureReason.ENCRYPTED] == 2
    assert failures[FailureReason.LOCKED] == 1
    assert FailureReason.CORRUPT not in failures


def test_last_run_is_the_newest_one(index_folder: Path) -> None:
    last = _service(index_folder).snapshot().last_run

    assert last is not None
    assert last.kind is RunKind.WATCH
    assert last.new == LAST_RUN_NEW
    assert last.failed == LAST_RUN_FAILED
    assert last.finished is not None


def test_pause_and_resume_flip_the_control_row(index_folder: Path) -> None:
    service = _service(index_folder)

    assert service.pause_ocr() is OcrRunState.PAUSED
    assert _stored_state(index_folder) == "paused"
    assert service.snapshot().ocr.paused is True

    assert service.resume_ocr() is OcrRunState.RUN
    assert _stored_state(index_folder) == "run"
    assert service.snapshot().ocr.paused is False


def test_pause_and_resume_are_idempotent(index_folder: Path) -> None:
    service = _service(index_folder)

    assert service.pause_ocr() is OcrRunState.PAUSED
    assert service.pause_ocr() is OcrRunState.PAUSED
    assert _stored_state(index_folder) == "paused"

    assert service.resume_ocr() is OcrRunState.RUN
    assert service.resume_ocr() is OcrRunState.RUN
    assert _stored_state(index_folder) == "run"


def test_resume_clears_a_stopped_state(index_folder: Path) -> None:
    conn = open_migrated_index(index_folder / "index.db")
    try:
        write_control(conn, OCR_KEY, OcrRunState.STOPPED.value)
    finally:
        conn.close()

    assert _service(index_folder).resume_ocr() is OcrRunState.RUN
    assert _stored_state(index_folder) == "run"


def _stored_state(folder: Path) -> str | None:
    conn = open_migrated_index(folder / "index.db")
    try:
        return read_control(conn, OCR_KEY)
    finally:
        conn.close()
