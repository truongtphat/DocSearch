# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Integration tests for indexing pass 2 (M3-T08): OCR of scanned pages after pass 1.

Real SQLite index, real queue, real PDFs generated here (synthetic text only). The pool is a
``FakeOcrPool`` (in-process, deterministic). Crash, lost-result and real-OCR cases are in
``test_pass_two_recovery.py``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileState, OcrMode, TextSource
from docsearch.ocr.base import OcrSettings
from docsearch.services.ocr_pass import OcrPassCounts
from tests.integration.indexing_support import T0, failure_of, write_pdf
from tests.integration.ocr_support import FakeClock, FakeEngine, write_layout_pdf
from tests.integration.pass_two_support import (
    DOC,
    NO_JOBS,
    fake_pool,
    hits_of,
    index_once,
    ocr_pass_for,
    page_of,
    pages_of,
    queue_counts_of,
    record_of,
    service_for,
    settings_for,
)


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


def test_mixed_folder_ends_with_every_page_searchable_and_states_correct(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    text_pdf = root / "text.pdf"
    write_pdf(text_pdf, ["clause one of the contract", "clause two of the contract"])
    write_layout_pdf(root / "scanned.pdf", [None])
    write_layout_pdf(root / "mixed.pdf", ["clause three of the contract", None])
    settings = settings_for(root)
    index_once(db, settings)
    text_before = pages_of(db, text_pdf)

    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock)).run()

    assert record_of(db, text_pdf).state is FileState.COMPLETE
    assert record_of(db, root / "scanned.pdf").state is FileState.COMPLETE
    assert record_of(db, root / "mixed.pdf").state is FileState.COMPLETE
    assert pages_of(db, text_pdf) == text_before, "text pages must not change"
    scanned = page_of(db, root / "scanned.pdf", 1)
    assert scanned.source is TextSource.OCR
    assert scanned.ocr_confidence == pytest.approx(0.88)
    assert page_of(db, root / "mixed.pdf", 1).source is TextSource.TEXT
    assert page_of(db, root / "mixed.pdf", 2).source is TextSource.OCR
    assert hits_of(db, root, "marker") == {("scanned.pdf", 1), ("mixed.pdf", 2)}
    assert hits_of(db, root, "clause") == {
        ("text.pdf", 1),
        ("text.pdf", 2),
        ("mixed.pdf", 1),
    }


def test_failed_page_fails_its_file_and_other_pages_stay_searchable(
    root: Path, db: Path, clock: FakeClock
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, ["clause alpha", None, None])
    engine = FakeEngine(fail_pages=frozenset({(DOC, 2)}))
    settings = settings_for(root)
    index_once(db, settings)

    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock)).run()

    assert record_of(db, doc).state is FileState.FAILED
    assert failure_of(db, doc).reason is FailureReason.OCR_FAILED
    assert engine.pages_called(DOC).count(2) == 3, "a page gets three attempts, then it fails"
    assert page_of(db, doc, 3).source is TextSource.OCR
    assert page_of(db, doc, 1).source is TextSource.TEXT
    assert hits_of(db, root, "marker") == {(DOC, 3)}
    assert hits_of(db, root, "clause") == {(DOC, 1)}


def test_changed_file_during_pass_two_drops_old_jobs_and_ocrs_new_version(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None])
    settings = settings_for(root)
    index_once(db, settings)
    stalled = fake_pool(db, engine, clock, workers_alive=0)
    ocr_pass_for(db, settings, clock, stalled).run()
    assert queue_counts_of(db, clock).pending == 1, "the first run queued the page and stopped"
    write_layout_pdf(doc, [None, None])

    index_once(db, settings)

    assert queue_counts_of(db, clock) == NO_JOBS, "pass 1 dropped the jobs of the old version"
    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock)).run()
    assert engine.pages_called(DOC) == [1, 2], "each page of the new version is read once"
    assert record_of(db, doc).state is FileState.COMPLETE
    assert page_of(db, doc, 2).text_original == "scanned sheet 2 marker doc"


def test_on_demand_mode_enqueues_nothing_until_files_are_asked_for(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None])
    settings = settings_for(root, OcrMode.ON_DEMAND)
    index_once(db, settings)
    pool = fake_pool(db, engine, clock)
    ocr = ocr_pass_for(db, settings, clock, pool)

    assert ocr.run() == OcrPassCounts()
    assert pool.starts == 0
    assert queue_counts_of(db, clock) == NO_JOBS
    assert record_of(db, doc).state is FileState.OCR_PENDING

    ocr.ocr_files([doc])

    assert pool.starts == 1
    assert record_of(db, doc).state is FileState.COMPLETE


def test_unchanged_rerun_does_not_enqueue_or_start_workers_again(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    write_layout_pdf(root / DOC, [None, None])
    settings = settings_for(root)
    index_once(db, settings)
    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock)).run()
    index_once(db, settings)
    second_pool = fake_pool(db, engine, clock)

    counts = ocr_pass_for(db, settings, clock, second_pool).run()

    assert counts == OcrPassCounts()
    assert second_pool.starts == 0
    assert engine.pages_called(DOC) == [1, 2]


def test_indexing_service_runs_pass_two_after_pass_one(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, [None])
    settings = settings_for(root)
    pool = fake_pool(db, engine, clock)
    ocr = ocr_pass_for(db, settings, clock, pool)

    service_for(db, settings, ocr).run()

    assert pool.starts == 1
    assert record_of(db, doc).state is FileState.COMPLETE


def test_configured_dpi_and_languages_reach_the_engine(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    write_layout_pdf(root / DOC, [None])
    settings = Settings(roots=(root,), ocr_dpi=150, languages=("en",))
    index_once(db, settings)

    ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock)).run()

    assert engine.settings_seen == [OcrSettings(languages="eng", dpi=150)]
