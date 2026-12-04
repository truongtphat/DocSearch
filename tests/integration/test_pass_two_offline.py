"""Pass 2 and offline source folders (M3-T08 fix round 1).

A scanned file waiting for OCR keeps its ``ocr_pending`` state while its root is away: no
jobs, no failure row, nothing lost. A complete file still goes ``offline`` and comes back
``complete``. The root is renamed to simulate an unplugged drive; no real document is used.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.domain.enums import FileState, TextSource
from docsearch.extractors.base import ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.services.indexing import IndexingService
from tests.integration.indexing_support import T0, Clock, write_pdf
from tests.integration.ocr_support import FakeClock, FakeEngine, write_layout_pdf
from tests.integration.pass_two_support import (
    DOC,
    NO_JOBS,
    fake_pool,
    hits_of,
    index_once,
    ocr_pass_for,
    page_of,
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


def _failure_row_count(db: Path, path: Path) -> int:
    conn = open_migrated_index(db)
    try:
        return 0 if FailureRepository(conn).get(path) is None else 1
    finally:
        conn.close()


def test_scanned_file_waits_while_its_root_is_away_and_is_ocred_when_back(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine, tmp_path: Path
) -> None:
    doc = root / DOC
    write_layout_pdf(doc, ["clause alpha", None])
    settings = settings_for(root)
    index_once(db, settings)
    away = tmp_path / "away"
    root.rename(away)
    waiting_pool = fake_pool(db, engine, clock)

    service_for(db, settings, ocr_pass_for(db, settings, clock, waiting_pool)).run()

    assert record_of(db, doc).state is FileState.OCR_PENDING
    assert _failure_row_count(db, doc) == 0, "a file whose root is away gets no failure row"
    assert queue_counts_of(db, clock) == NO_JOBS
    assert waiting_pool.starts == 0, "no worker is started for a file that cannot be read"
    assert engine.calls == []

    away.rename(root)
    service_for(db, settings, ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock))).run()

    assert record_of(db, doc).state is FileState.COMPLETE
    assert page_of(db, doc, 2).source is TextSource.OCR
    assert page_of(db, doc, 1).source is TextSource.TEXT
    assert engine.pages_called(DOC) == [2]
    assert hits_of(db, root, "marker") == {(DOC, 2)}


def test_complete_file_goes_offline_and_comes_back_complete(
    root: Path, db: Path, tmp_path: Path
) -> None:
    doc = root / "text.pdf"
    write_pdf(doc, ["clause one of the contract"])
    settings = settings_for(root)
    index_once(db, settings)
    away = tmp_path / "away"

    root.rename(away)
    index_once(db, settings)
    assert record_of(db, doc).state is FileState.OFFLINE

    away.rename(root)
    index_once(db, settings)
    assert record_of(db, doc).state is FileState.COMPLETE


def test_offline_root_is_not_a_failure_for_pass_two_wiring(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine, tmp_path: Path
) -> None:
    write_layout_pdf(root / DOC, [None])
    settings = settings_for(root)
    index_once(db, settings)
    root.rename(tmp_path / "away")
    pool = fake_pool(db, engine, clock)
    service = IndexingService(
        settings,
        connect=lambda: open_migrated_index(db),
        registry=ExtractorRegistry([PdfExtractor()]),
        clock=Clock(T0),
        ocr=ocr_pass_for(db, settings, clock, pool),
    )

    service.run()

    assert pool.starts == 0
    assert _failure_row_count(db, root / DOC) == 0
