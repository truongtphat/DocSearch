# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Helpers for the pass-2 integration tests (M3-T08): fake engine, fake pool, clock, PDFs.

``FakeOcrPool`` has the parent-side pool's shape but runs in-process: each ``poll_results``
claims and OCRs jobs through the real ``OcrJobQueue``, so claims, leases and fencing are real.
It can drop a result after its job is completed (a lost queue flush), deliver a result twice,
and stop in the middle of a claim (a killed worker). No real document is used.
"""

from __future__ import annotations

import io
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from docsearch.domain.models import OcrJob
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.queue import OcrJobQueue
from docsearch.jobs.worker_proc import OcrPageResult
from docsearch.jobs.workers import PoolProgress
from docsearch.ocr.base import (
    OcrError,
    OcrResult,
    OcrSettings,
    OcrUnavailableError,
    find_tesseract_exe,
)
from docsearch.ocr.tesseract_engine import tessdata_folder
from tests.integration.indexing_support import PAGE_SIZE, SimulatedCrashError

FONT = "notos"
WORKER = "fake-worker"
SCAN_PIXELS = 200
SCAN_GREY = 230


class FakePageError(OcrError):
    """The fake engine could not read a page (the message is never stored)."""


class FakeClock:
    """A clock the test moves by hand. Usable as a callable and as the queue's ``Clock``."""

    def __init__(self, now: datetime) -> None:
        self._now = now

    def now(self) -> datetime:
        return self._now

    def __call__(self) -> datetime:
        return self._now

    def advance(self, seconds: float) -> None:
        self._now = self._now + timedelta(seconds=seconds)


@dataclass
class FakeEngine:
    """Deterministic OCR: the text names the page and the file stem; some pages always fail."""

    fail_pages: frozenset[tuple[str, int]] = frozenset()
    calls: list[tuple[str, int]] = field(default_factory=list)
    settings_seen: list[OcrSettings] = field(default_factory=list)
    # When True and the caller asks for it, the page PDF is a generated one-page PDF whose
    # text layer is the same marker as the OCR text (M3-T09 copies).
    with_pdf: bool = False

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        self.calls.append((pdf.name, page_no))
        self.settings_seen.append(settings)
        if (pdf.name, page_no) in self.fail_pages:
            raise FakePageError("synthetic page failure")
        text = f"scanned sheet {page_no} marker {pdf.stem}"
        pdf_bytes = one_page_pdf(text) if self.with_pdf and settings.want_pdf_page else None
        return OcrResult(text=text, mean_confidence=88.0, pdf_page_bytes=pdf_bytes)

    def pages_called(self, name: str) -> list[int]:
        return [page for file_name, page in self.calls if file_name == name]


@dataclass
class FakeOcrPool:
    """In-process stand-in for ``OcrWorkerPool``. Behaviour is set by the test before the run."""

    db: Path
    engine: FakeEngine
    clock: FakeClock
    workers_alive: int = 1
    lose: dict[tuple[str, int], int] = field(default_factory=dict)
    duplicate: bool = False
    crash_on_claim: int | None = None
    ocr_settings: OcrSettings = field(default_factory=OcrSettings)
    starts: int = 0
    claims: int = 0
    _conn: IndexConnection | None = field(default=None, init=False)
    _queue: OcrJobQueue | None = field(default=None, init=False)

    def start(self) -> None:
        self.starts += 1
        self._conn = open_migrated_index(self.db)
        self._queue = OcrJobQueue(self._conn, self.clock)

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
        self._conn = None
        self._queue = None

    def progress(self) -> PoolProgress:
        return PoolProgress(
            done=0,
            total_known=0,
            pages_per_minute=0.0,
            eta_seconds=None,
            workers_alive=self.workers_alive,
        )

    def poll_results(self) -> Iterator[OcrPageResult]:
        queue = self._require_queue()
        if self.workers_alive == 0:
            return
        while True:
            job = queue.claim(WORKER)
            if job is None:
                return
            self.claims += 1
            if self.claims == self.crash_on_claim:
                raise SimulatedCrashError("worker killed while holding a claim")
            yield from self._run_one(queue, job)

    def _run_one(self, queue: OcrJobQueue, job: OcrJob) -> Iterator[OcrPageResult]:
        path = queue.file_path(job.file_id)
        if path is None:
            queue.fail(job, "file-missing")
            return
        try:
            ocr = self.engine.ocr_page(path, job.page, self.ocr_settings)
        except OcrError as exc:
            queue.fail(job, type(exc).__name__)
            return
        queue.complete(job)
        if self._take_loss(path.name, job.page):
            return
        result = OcrPageResult(
            job.file_id, job.page, WORKER, ocr.text, ocr.mean_confidence, ocr.pdf_page_bytes
        )
        yield result
        if self.duplicate:
            yield result

    def _take_loss(self, name: str, page: int) -> bool:
        remaining = self.lose.get((name, page), 0)
        if remaining <= 0:
            return False
        self.lose[(name, page)] = remaining - 1
        return True

    def _require_queue(self) -> OcrJobQueue:
        if self._queue is None:
            raise RuntimeError("the fake pool is not started")
        return self._queue


def write_layout_pdf(path: Path, layout: Sequence[str | None]) -> None:
    """Write a PDF with one page per entry: a text page for a string, an image page for None.

    Image pages have no text layer, so pass 1 marks them as scanned units.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    font = pymupdf.Font(FONT)
    try:
        for entry in layout:
            page = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
            if entry is None:
                page.insert_image(page.rect, stream=_grey_png())
            else:
                page.insert_font(fontname=FONT, fontbuffer=font.buffer)
                page.insert_text((56, 100), entry, fontname=FONT, fontsize=11)
        doc.save(str(path))
    finally:
        doc.close()


def one_page_pdf(text: str) -> bytes:
    """A one-page PDF with ``text`` as its text layer (stands in for an OCR'd page PDF)."""
    doc = pymupdf.open()
    try:
        page = doc.new_page(width=PAGE_SIZE[0], height=PAGE_SIZE[1])
        page.insert_text((56, 100), text, fontname="helv", fontsize=11)
        data: bytes = doc.tobytes()
    finally:
        doc.close()
    return data


def _grey_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("L", (SCAN_PIXELS, SCAN_PIXELS), color=SCAN_GREY).save(buffer, format="PNG")
    return buffer.getvalue()


def skip_without_tesseract() -> None:
    """Skip a real-OCR test when the Tesseract program or its language data is missing."""
    try:
        find_tesseract_exe(None)
        tessdata_folder(OcrSettings())
    except OcrUnavailableError:
        pytest.skip("Tesseract or TESSDATA_PREFIX is not available on this machine")
