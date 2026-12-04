# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Recovery cases of indexing pass 2 (M3-T08): crash, lost or duplicated results, deletion.

Also one real-OCR test (marker ``ocr``) that runs the real worker pool with Tesseract on a
scanned page generated from set A. The fake-pool cases are in ``test_pass_two.py``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from docsearch.accuracy.metrics import cer
from docsearch.domain.enums import FailureReason, FileState, TextSource
from docsearch.domain.models import JobCounts
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.base import OcrSettings, OcrUnavailableError, find_tesseract_exe
from docsearch.ocr.tesseract_engine import TesseractEngine, tessdata_folder
from tests.integration.indexing_support import T0, SimulatedCrashError, failure_of
from tests.integration.ocr_support import FakeClock, FakeEngine, write_layout_pdf
from tests.integration.pass_two_support import (
    DOC,
    NO_JOBS,
    fake_pool,
    index_once,
    ocr_pass_for,
    ocr_pass_with,
    page_of,
    pages_of,
    queue_counts_of,
    record_of,
    settings_for,
)
from tests.ocr.contract import scan_set

LEASE_PLUS_SECONDS = 200.0
MAX_ATTEMPTS = 3


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(T0)


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


def test_resume_after_crash_recovers_the_lease_and_does_not_redo_done_pages(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None, None, None])
    settings = settings_for(root)
    index_once(db, settings)

    with pytest.raises(SimulatedCrashError):
        ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock, crash_on_claim=2)).run()
    assert queue_counts_of(db, clock) == JobCounts(pending=1, running=1, done=1, failed=0)

    clock.advance(LEASE_PLUS_SECONDS)
    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock)).run()

    assert engine.calls == [(DOC, 1), (DOC, 2), (DOC, 3)], "page 1 is not read twice"
    assert record_of(db, doc).state is FileState.COMPLETE
    assert len(pages_of(db, doc)) == 3


def test_lost_result_is_reconciled_and_the_page_is_read_again(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None, None])
    settings = settings_for(root)
    index_once(db, settings)

    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock, lose={(DOC, 2): 1})).run()

    assert engine.pages_called(DOC) == [1, 2, 2]
    assert record_of(db, doc).state is FileState.COMPLETE
    assert page_of(db, doc, 2).source is TextSource.OCR


def test_result_lost_every_time_fails_the_file_after_max_attempts(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None, None])
    settings = settings_for(root)
    index_once(db, settings)

    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock, lose={(DOC, 2): 99})).run()

    assert engine.pages_called(DOC).count(2) == MAX_ATTEMPTS
    assert queue_counts_of(db, clock).failed == 1
    assert record_of(db, doc).state is FileState.FAILED
    assert failure_of(db, doc).reason is FailureReason.OCR_FAILED
    assert page_of(db, doc, 1).source is TextSource.OCR


def test_duplicated_result_is_stored_as_one_page(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None, None])
    settings = settings_for(root)
    index_once(db, settings)

    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock, duplicate=True)).run()

    assert [page.number for page in pages_of(db, doc)] == [1, 2]
    assert record_of(db, doc).state is FileState.COMPLETE


def test_deleted_file_drops_its_queued_jobs(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None])
    settings = settings_for(root)
    index_once(db, settings)
    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock, workers_alive=0)).run()
    assert queue_counts_of(db, clock).pending == 1

    doc.unlink()
    index_once(db, settings)

    assert queue_counts_of(db, clock) == NO_JOBS


@pytest.mark.ocr
def test_real_tesseract_reads_a_scanned_set_a_page(
    tmp_path: Path, db: Path, clock: FakeClock
) -> None:
    _skip_without_tesseract()
    sample = scan_set(tmp_path / "generated", 1)[0]
    root = tmp_path / "real"
    root.mkdir()
    shutil.copy(sample.pdf, root / "scan.pdf")
    settings = settings_for(root)
    index_once(db, settings)
    ocr = ocr_pass_with(
        db, settings, clock, lambda ocr: OcrWorkerPool(db, TesseractEngine.name, ocr, workers=1)
    )
    ocr.run()

    page = page_of(db, root / "scan.pdf", 1)
    assert page.source is TextSource.OCR
    assert cer(sample.truth.units[0].text, page.text_original) < 0.1
    assert record_of(db, root / "scan.pdf").state is FileState.COMPLETE


def _skip_without_tesseract() -> None:
    try:
        find_tesseract_exe(None)
        tessdata_folder(OcrSettings())
    except OcrUnavailableError:
        pytest.skip("Tesseract or TESSDATA_PREFIX is not available on this machine")
