# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Memory budget under real OCR (M3-T13).

Twelve A3 pages (842 x 1191 pt) are scanned at 400 DPI with the ``office_scan`` profile, the
scan is indexed, and pass 2 runs with the real worker pool (two Tesseract workers). A sampler
records the RSS of the main process plus its children every 50 ms. The test asserts the peak
is below 1.5 GiB, that every page was stored, and that no worker process is left running.
The numbers are printed for the changelog. The pages are fictional text; no real document is
used. Marked ``slow`` and ``ocr``: it runs only when asked for and needs Tesseract.
"""

from __future__ import annotations

import shutil
import time
from dataclasses import replace
from pathlib import Path

import psutil
import pymupdf
import pytest
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock, skip_without_tesseract
from tests.integration.pass_two_support import (
    index_once,
    ocr_pass_with,
    pages_of,
    record_of,
    settings_for,
)
from tests.performance.rss import PeakRss

from docsearch.domain.enums import FileState, TextSource
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch_testkit.scan_gen import Profile, load_profiles, make_scanned_copy
from docsearch_testkit.truth import TruthFile, TruthUnit, write_truth

PAGE_COUNT = 12
PAGE_WIDTH, PAGE_HEIGHT = 842, 1191  # A3 in points
SCAN_DPI = 400
PROFILE_NAME = "office_scan"
WORKERS = 2
PEAK_RSS_LIMIT_BYTES = 1_610_612_736  # 1.5 GiB
RSS_SAMPLE_SECONDS = 0.05
SECONDS_PER_MINUTE = 60.0
SCAN_SEED = 2026
FONT = "notos"
FONT_SIZE = 11
MARGIN = 56
LINE_STEP = 24
LINES_PER_PAGE = 40
SOURCE_NAME = "a3_source.pdf"
SCAN_NAME = "a3_scan.pdf"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(T0)


def page_lines(number: int) -> list[str]:
    """Fictional Vietnamese lines for page ``number``."""
    return [
        f"Điều {row + 1} trang {number}: Công ty mẫu Hải Vân ghi nhận khoản {row * 7 + 3} "
        "tổng cộng 1.500.000 VND theo thỏa thuận mẫu."
        for row in range(LINES_PER_PAGE)
    ]


def write_a3_source(path: Path) -> None:
    """Write a text-only A3 PDF of fictional pages and its truth sidecar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    font = pymupdf.Font(FONT)
    units: list[TruthUnit] = []
    doc = pymupdf.open()
    try:
        for number in range(1, PAGE_COUNT + 1):
            page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
            page.insert_font(fontname=FONT, fontbuffer=font.buffer)
            lines = page_lines(number)
            for row, line in enumerate(lines):
                baseline = MARGIN + row * LINE_STEP
                page.insert_text((MARGIN, baseline), line, fontname=FONT, fontsize=FONT_SIZE)
            units.append(TruthUnit(number=number, text="\n".join(lines)))
        doc.save(str(path))
    finally:
        doc.close()
    write_truth(path, TruthFile(file=path.name, kind="pdf", units=tuple(units), seed=SCAN_SEED))


def a3_profile() -> Profile:
    """The ``office_scan`` damage at the 400 DPI this test needs (the profile says 300)."""
    return replace(load_profiles()[PROFILE_NAME], dpi=SCAN_DPI)


def _still_running(pid: int) -> bool:
    try:
        status = psutil.Process(pid).status()
    except psutil.NoSuchProcess:
        return False
    return status != psutil.STATUS_ZOMBIE


@pytest.mark.slow
@pytest.mark.ocr
def test_two_ocr_workers_stay_under_the_memory_budget(tmp_path: Path, clock: FakeClock) -> None:
    skip_without_tesseract()
    source = tmp_path / "generated" / SOURCE_NAME
    write_a3_source(source)
    scan = tmp_path / "scans" / SCAN_NAME
    make_scanned_copy(source, scan, a3_profile(), seed=SCAN_SEED)
    root = tmp_path / "source"
    root.mkdir()
    shutil.copy(scan, root / SCAN_NAME)
    db = tmp_path / "index.db"
    settings = settings_for(root)
    index_once(db, settings)
    ocr = ocr_pass_with(
        db,
        settings,
        clock,
        lambda ocr_settings: OcrWorkerPool(db, TesseractEngine.name, ocr_settings, workers=WORKERS),
    )

    started = time.perf_counter()
    with PeakRss(RSS_SAMPLE_SECONDS, include_children=True) as sampler:
        counts = ocr.run()
    seconds = time.perf_counter() - started

    assert counts.pages_stored == PAGE_COUNT
    assert counts.files_complete == 1
    assert counts.files_failed == 0
    assert record_of(db, root / SCAN_NAME).state is FileState.COMPLETE
    stored = {page.number: page.source for page in pages_of(db, root / SCAN_NAME)}
    assert stored == {number: TextSource.OCR for number in range(1, PAGE_COUNT + 1)}
    assert sampler.child_pids, "no worker process was seen while sampling"
    assert not [pid for pid in sampler.child_pids if _still_running(pid)], "a worker is left"
    assert not psutil.Process().children(recursive=True), "a child process is left"

    pages_per_minute = counts.pages_stored / seconds * SECONDS_PER_MINUTE
    print(
        f"\nOCR_MEM pages={PAGE_COUNT} workers={WORKERS} dpi={SCAN_DPI} "
        f"peak_mb={sampler.peak / 1024**2:.0f} total_s={seconds:.1f} "
        f"pages_per_min={pages_per_minute:.1f}"
    )
    assert sampler.peak < PEAK_RSS_LIMIT_BYTES
