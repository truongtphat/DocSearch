# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Helpers for the indexing pass-1 integration tests (M2-T08).

Synthetic documents, a scripted extractor (to simulate crashes and changes while reading),
a movable clock, and read-back helpers that go through the repositories only.
"""

from __future__ import annotations

import io
import os
import sqlite3
import zipfile
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pymupdf
from PIL import Image

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, RunKind
from docsearch.domain.models import ExtractedPage, FailureRecord, FileRecord, PageRecord, RunSummary
from docsearch.extractors.base import Extractor, ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.bookkeeping import FailureRepository, RunRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import FileRepository, PageRepository
from docsearch.services.indexing import IndexingService

FONT = "notos"
PAGE_SIZE = (595, 842)
DAY = timedelta(days=1)
T0 = datetime(2026, 1, 10, 9, 0, tzinfo=UTC)
CONTRACT_TEXT = "Hợp đồng mua bán số 12 ngày 3 tháng 4 năm 2024"
INVOICE_TEXT = "Hoa don so 9921 tong cong 1.500.000 VND"


class SimulatedCrashError(BaseException):
    """Stands in for a killed process: not an ``Exception``, so no handler catches it."""


class ScriptedExtractor:
    """PDF extractor for tests: counts calls and runs ``after_first`` once unit 1 is consumed."""

    kind: FileKind = FileKind.PDF
    unit_label: str = "page"

    def __init__(self, after_first: Callable[[Path], None] | None = None) -> None:
        self._inner: Extractor = PdfExtractor()
        self._after_first = after_first
        self.calls = 0

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        return self._inner.can_handle(path, sniffed)

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        self.calls += 1
        for number, unit in enumerate(self._inner.iter_pages(path), start=1):
            yield unit
            if number == 1 and self._after_first is not None:
                self._after_first(path)


class Clock:
    """A clock the test moves forward by hand."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def write_pdf(path: Path, pages: Sequence[str]) -> None:
    """Write a text PDF with one line per page (synthetic text only)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    font = pymupdf.Font(FONT)
    try:
        for text in pages:
            page = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
            page.insert_font(fontname=FONT, fontbuffer=font.buffer)
            page.insert_text((56, 100), text, fontname=FONT, fontsize=11)
        doc.save(str(path))
    finally:
        doc.close()


def write_scanned_pdf(path: Path) -> None:
    """Write a PDF whose only page is a picture (no text layer)."""
    buffer = io.BytesIO()
    Image.new("L", (200, 200), color=230).save(buffer, format="PNG")
    doc = pymupdf.open()
    try:
        page = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
        page.insert_image(page.rect, stream=buffer.getvalue())
        doc.save(str(path))
    finally:
        doc.close()


def write_docx(path: Path) -> None:
    """Write a minimal DOCX container (enough for the sniffer; no extractor reads it yet)."""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("word/document.xml", "<w:document/>")


def bump_mtime(path: Path) -> None:
    """Move the modification time forward by ten seconds without touching the content."""
    st = path.stat()
    os.utime(path, ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000_000))


@contextmanager
def opened(db: Path) -> Iterator[sqlite3.Connection]:
    conn = open_migrated_index(db)
    try:
        yield conn
    finally:
        conn.close()


def make_service(
    root: Path,
    db: Path,
    *,
    extractor: Extractor | None = None,
    clock: Clock | None = None,
) -> IndexingService:
    settings = Settings(roots=(root,))
    registry = ExtractorRegistry([PdfExtractor() if extractor is None else extractor])
    return IndexingService(
        settings,
        connect=lambda: open_migrated_index(db),
        registry=registry,
        clock=Clock(T0) if clock is None else clock,
    )


def run_once(
    root: Path,
    db: Path,
    *,
    extractor: Extractor | None = None,
    clock: Clock | None = None,
) -> RunSummary:
    return make_service(root, db, extractor=extractor, clock=clock).run(RunKind.MANUAL)


def file_row(db: Path, path: Path) -> FileRecord | None:
    with opened(db) as conn:
        return FileRepository(conn).get_by_path(path)


def page_texts(db: Path, path: Path) -> list[str]:
    with opened(db) as conn:
        record = FileRepository(conn).get_by_path(path)
        if record is None or record.id is None:
            return []
        return [page.text_original for page in PageRepository(conn).iter_pages(record.id)]


def failure_of(db: Path, path: Path) -> FailureRecord:
    with opened(db) as conn:
        record = FailureRepository(conn).get(path)
    assert record is not None, f"no failure recorded for {path.name}"
    return record


def run_row_finished(db: Path, run_id: int) -> bool:
    with opened(db) as conn:
        summary = RunRepository(conn).get(run_id)
        return summary is not None and summary.finished is not None


def record_id(record: FileRecord) -> int:
    assert record.id is not None
    return record.id


def hash_of(db: Path, path: Path) -> str:
    record = file_row(db, path)
    assert record is not None and record.hash is not None
    return record.hash


def page_tokens(db: Path, path: Path) -> str:
    with opened(db) as conn:
        record = FileRepository(conn).get_by_path(path)
        assert record is not None
        pages: list[PageRecord] = list(PageRepository(conn).iter_pages(record_id(record)))
    return " ".join(page.extra_tokens for page in pages)
