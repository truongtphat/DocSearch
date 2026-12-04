# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Shared helpers for the pass-2 integration tests (M3-T08): settings, passes, read-backs.

Every read goes through the repositories or the queue; no SQL lives here.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.domain.enums import OcrMode, RunKind
from docsearch.domain.models import FileRecord, JobCounts, PageRecord, SearchHit
from docsearch.extractors.base import ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import PageRepository
from docsearch.jobs.queue import OcrJobQueue
from docsearch.ocr.base import OcrSettings
from docsearch.services.indexing import IndexingService
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.ocr_pass import OcrPass, OcrPool
from docsearch.services.ocr_results import PageCopySink
from docsearch.services.search import SearchService
from docsearch.text import languages
from tests.integration.indexing_support import T0, Clock, file_row, record_id
from tests.integration.ocr_support import FakeClock, FakeEngine, FakeOcrPool

DOC = "doc.pdf"
NO_JOBS = JobCounts(pending=0, running=0, done=0, failed=0)


def settings_for(root: Path, mode: OcrMode = OcrMode.INDEX_ONLY) -> Settings:
    return Settings(roots=(root,), ocr_mode=mode)


def service_for(db: Path, settings: Settings, ocr: OcrPass | None) -> IndexingService:
    """The indexing service; ``ocr`` is attached only when a test wants pass 2 automatically."""
    return IndexingService(
        settings,
        connect=lambda: open_migrated_index(db),
        registry=ExtractorRegistry([PdfExtractor()]),
        clock=Clock(T0),
        ocr=ocr,
    )


def index_once(db: Path, settings: Settings) -> None:
    """Pass 1 only (no OCR pass attached)."""
    service_for(db, settings, None).run(RunKind.MANUAL)


def ocr_pass_with(
    db: Path,
    settings: Settings,
    clock: FakeClock,
    pool_factory: Callable[[OcrSettings], OcrPool],
    copies: PageCopySink | None = None,
) -> OcrPass:
    """Pass 2 whose pool comes from ``pool_factory``, which receives the pass's OcrSettings."""
    packs = languages.builtin_registry().enabled(settings.languages)
    return OcrPass(
        settings,
        connect=lambda: open_migrated_index(db),
        queue_factory=lambda conn: OcrJobQueue(conn, clock),
        pool_factory=pool_factory,
        packs=packs,
        builder=make_page_builder(packs),
        registry=ExtractorRegistry([PdfExtractor()]),
        clock=clock,
        sleep=lambda _seconds: None,
        copies=copies,
    )


def ocr_pass_for(db: Path, settings: Settings, clock: FakeClock, pool: FakeOcrPool) -> OcrPass:
    """Pass 2 with a fake pool; the pool records the OcrSettings the pass hands it."""

    def bound(ocr: OcrSettings) -> FakeOcrPool:
        pool.ocr_settings = ocr
        return pool

    return ocr_pass_with(db, settings, clock, bound)


def fake_pool(
    db: Path,
    engine: FakeEngine,
    clock: FakeClock,
    *,
    workers_alive: int = 1,
    lose: dict[tuple[str, int], int] | None = None,
    duplicate: bool = False,
    crash_on_claim: int | None = None,
) -> FakeOcrPool:
    return FakeOcrPool(
        db,
        engine,
        clock,
        workers_alive=workers_alive,
        lose={} if lose is None else lose,
        duplicate=duplicate,
        crash_on_claim=crash_on_claim,
    )


def record_of(db: Path, path: Path) -> FileRecord:
    stored = file_row(db, path)
    assert stored is not None, f"{path.name} is not indexed"
    return stored


def pages_of(db: Path, path: Path) -> list[PageRecord]:
    conn = open_migrated_index(db)
    try:
        return list(PageRepository(conn).iter_pages(record_id(record_of(db, path))))
    finally:
        conn.close()


def page_of(db: Path, path: Path, number: int) -> PageRecord:
    matches = [page for page in pages_of(db, path) if page.number == number]
    assert matches, f"page {number} of {path.name} is not stored"
    return matches[0]


def queue_counts_of(db: Path, clock: FakeClock) -> JobCounts:
    conn = open_migrated_index(db)
    try:
        return OcrJobQueue(conn, clock).counts()
    finally:
        conn.close()


def hits_of(db: Path, root: Path, text: str) -> set[tuple[str, int]]:
    """(file name, page number) of every hit for ``text`` over the whole index."""
    search = SearchService(settings_for(root), connect=lambda: open_migrated_index(db))
    hits: tuple[SearchHit, ...] = search.search(text).hits
    return {(hit.file_path.name, hit.unit_number) for hit in hits}
