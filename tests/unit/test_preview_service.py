"""PreviewService (M5-T04) on synthetic files and a seeded index: matches, highlights, errors.

The index is seeded with the same page text as the PDF on disk, through the search-form
normaliser of the shipped packs, so ``matches_in_file`` sees what a search sees. The OCR tests use
a fake word-box engine (always run) and the real Tesseract engine (marker ``ocr``, skipped when
the language data is missing).
"""

from __future__ import annotations

import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pymupdf
import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.domain.preview import WordBox
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.extractors.docx import DocxExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.ocr.base import OcrError, OcrSettings
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.services.preview import PreviewError, PreviewMissingError, PreviewService
from docsearch.text import languages
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch_testkit.docx_gen import generate_docx_set
from tests.preview_fixtures import make_scanned_pdf, make_text_pdf
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

PACKS = languages.builtin_registry().enabled(("vi", "en"))
NORMALIZER = Normalizer(PACKS)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PAGES = [
    ["Hợp đồng thuê nhà", "alpha beta"],
    ["không có từ cần tìm"],
    ["hop dong hopper"],
]
TOLERANCE_FRACTION = 0.005
SCAN_LINES = ["contract number forty two"]
PAGE_WIDTH = 300.0
PAGE_HEIGHT = 400.0


class FakeEngine:
    """A word-box engine that returns fixed boxes and counts its calls."""

    name = "fake"

    def __init__(self, boxes: tuple[WordBox, ...] = ()) -> None:
        self.boxes = boxes
        self.calls = 0

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> Any:
        raise AssertionError("the preview must use ocr_words, not ocr_page")

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        self.calls += 1
        return self.boxes


class FailingEngine(FakeEngine):
    """A word-box engine whose OCR fails."""

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        raise OcrError("OCR failed on page 1")


def _service(db: Path, engine: Any = None) -> PreviewService:
    return PreviewService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=lambda: open_migrated_index(db),
        engine=engine,
    )


def _seed(folder: Path, pdf: Path, pages: list[list[str]]) -> Path:
    """Index ``pdf`` with one stored page per list of lines; returns the index path."""
    db = folder / "index.db"
    conn = open_index(folder)
    add_file(
        conn,
        pdf,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(number, "\n".join(lines)) for number, lines in enumerate(pages, 1)],
    )
    conn.close()
    return db


@pytest.fixture
def text_file(tmp_path: Path) -> Iterator[tuple[Path, Path]]:
    """A three-page text PDF and its index. Yields ``(pdf, index db)``."""
    pdf = make_text_pdf(tmp_path / "hop_dong.pdf", PAGES)
    yield pdf, _seed(tmp_path, pdf, PAGES)


def _expected_fraction(pdf: Path, word: str, page_no: int = 1) -> tuple[float, float, float, float]:
    with pymupdf.open(pdf) as doc:
        page = doc[page_no - 1]
        rect = page.search_for(word)[0]
        width, height = page.rect.width, page.rect.height
    return rect.x0 / width, rect.y0 / height, rect.x1 / width, rect.y1 / height


def _assert_close(actual: tuple[float, ...], expected: tuple[float, ...]) -> None:
    assert len(actual) == len(expected)
    for got, want in zip(actual, expected, strict=True):
        assert abs(got - want) <= TOLERANCE_FRACTION


def test_matches_in_file_lists_exactly_the_pages_a_search_finds(
    text_file: tuple[Path, Path],
) -> None:
    pdf, db = text_file
    service = _service(db)
    assert service.matches_in_file(pdf, ["hop"]) == (1, 3)
    assert service.matches_in_file(pdf, ["Hợp"]) == (1, 3)
    assert service.matches_in_file(pdf, ["beta", "nhà"]) == (1,)
    assert service.matches_in_file(pdf, ["khong"]) == (2,)
    assert service.matches_in_file(pdf, ["   "]) == ()
    assert service.matches_in_file(pdf, ["xyzzy"]) == ()


def test_text_page_highlights_sit_on_the_matched_words(text_file: tuple[Path, Path]) -> None:
    pdf, db = text_file
    preview = _service(db).preview(pdf, 1, ["Hợp đồng"])
    assert preview.text is None
    assert preview.image_png is not None
    assert preview.image_png.startswith(PNG_SIGNATURE)
    assert (preview.match_count, preview.unit_count) == (2, 3)
    assert len(preview.highlights) == 2
    expected = [_expected_fraction(pdf, "Hợp"), _expected_fraction(pdf, "đồng")]
    for highlight, rect in zip(preview.highlights, expected, strict=True):
        _assert_close(
            (highlight.x0, highlight.y0, highlight.x1, highlight.y1),
            rect,
        )


def test_page_without_the_word_has_no_highlights(text_file: tuple[Path, Path]) -> None:
    pdf, db = text_file
    preview = _service(db).preview(pdf, 2, ["hop"])
    assert preview.highlights == ()
    assert preview.match_count == 0


def test_missing_file_is_reported_as_missing(tmp_path: Path) -> None:
    service = _service(tmp_path / "index.db")
    with pytest.raises(PreviewMissingError):
        service.preview(tmp_path / "gone.pdf", 1, ["hop"])


def test_unit_outside_the_file_is_a_preview_error(text_file: tuple[Path, Path]) -> None:
    pdf, db = text_file
    with pytest.raises(PreviewError):
        _service(db).preview(pdf, 9, ["hop"])


def test_unsupported_file_is_a_preview_error(tmp_path: Path) -> None:
    junk = tmp_path / "notes.pdf"
    junk.write_bytes(b"this is not a document")
    with pytest.raises(PreviewError):
        _service(tmp_path / "index.db").preview(junk, 1, ["hop"])


def test_word_file_preview_is_text_with_highlighted_spans(tmp_path: Path) -> None:
    path = generate_docx_set(tmp_path / "docx", count=1)[0]
    all_units = list(DocxExtractor().iter_pages(path))
    unit = next(item for item in all_units if item.text)
    word = next(match.group(0) for match in re.finditer(r"[^\W\d_]{4,}", unit.text or ""))
    preview = _service(tmp_path / "index.db").preview(path, unit.number, [word])
    assert preview.image_png is None
    assert preview.highlights == ()
    assert preview.text == to_nfc(unit.text or "")
    assert preview.unit_count == len(all_units)
    assert preview.match_count >= 1
    wanted = NORMALIZER.normalize_for_search(word)
    for start, end in preview.text_spans:
        assert NORMALIZER.normalize_for_search(preview.text[start:end]) == wanted


def test_scanned_page_highlights_use_the_ocr_word_boxes(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    boxes = (
        WordBox("contract", 50.0, 80.0, 120.0, 100.0),
        WordBox("number", 125.0, 80.0, 180.0, 100.0),
    )
    engine = FakeEngine(boxes)
    service = _service(tmp_path / "index.db", engine)
    preview = service.preview(pdf, 1, ["contract"])
    assert preview.match_count == 1
    highlight = preview.highlights[0]
    _assert_close(
        (highlight.x0, highlight.y0, highlight.x1, highlight.y1),
        (50 / 300, 80 / 400, 120 / 300, 100 / 400),
    )
    assert engine.calls == 1


def test_ocr_boxes_are_cached_per_page(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    engine = FakeEngine((WordBox("contract", 50.0, 80.0, 120.0, 100.0),))
    service = _service(tmp_path / "index.db", engine)
    service.preview(pdf, 1, ["contract"])
    second = service.preview(pdf, 1, ["number"])
    assert second.match_count == 0
    assert engine.calls == 1


def test_scanned_page_without_an_ocr_engine_has_no_highlights(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    preview = _service(tmp_path / "index.db").preview(pdf, 1, ["contract"])
    assert preview.image_png is not None
    assert preview.highlights == ()


def test_ocr_failure_is_raised_not_hidden(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    service = _service(tmp_path / "index.db", FailingEngine())
    with pytest.raises(DocSearchError):
        service.preview(pdf, 1, ["contract"])


@pytest.mark.ocr
def test_tesseract_highlight_sits_on_the_scanned_word(tmp_path: Path) -> None:
    try:
        tessdata = Path(pymupdf.get_tessdata())
    except RuntimeError:
        pytest.skip("Tesseract language data is not installed (TESSDATA_PREFIX)")
    if not (tessdata / "eng.traineddata").is_file():
        pytest.skip("Tesseract English language data is missing")
    source = make_text_pdf(tmp_path / "source.pdf", [SCAN_LINES])
    scan = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    settings = OcrSettings(languages="eng")
    engine = TesseractEngine()
    service = PreviewService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=lambda: open_migrated_index(tmp_path / "index.db"),
        engine=engine,
        ocr_settings=settings,
    )
    preview = service.preview(scan, 1, ["contract"])
    ocr_box = next(box for box in engine.ocr_words(scan, 1, settings) if box.text == "contract")
    page_width, page_height = PAGE_WIDTH, PAGE_HEIGHT
    expected = (
        ocr_box.x0 / page_width,
        ocr_box.y0 / page_height,
        ocr_box.x1 / page_width,
        ocr_box.y1 / page_height,
    )
    assert preview.match_count == 1
    highlight = preview.highlights[0]
    _assert_close((highlight.x0, highlight.y0, highlight.x1, highlight.y1), expected)
    # The text layer of the same words (the source PDF) puts the centre of the highlight inside
    # the word's own rectangle; OCR boxes cover the glyph body, so they are shorter than it.
    x0, y0, x1, y1 = _expected_fraction(source, "contract")
    centre_x = (highlight.x0 + highlight.x1) / 2
    centre_y = (highlight.y0 + highlight.y1) / 2
    assert x0 <= centre_x <= x1
    assert y0 <= centre_y <= y1


def test_scanned_page_marks_a_code_or_phrase_only_where_its_words_are_together(
    tmp_path: Path,
) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    boxes = (
        WordBox("01", 10.0, 10.0, 30.0, 20.0),
        WordBox("HĐ.01.IB2500199354.09.270625", 10.0, 30.0, 200.0, 40.0),
        WordBox("hop", 10.0, 50.0, 40.0, 60.0),
        WordBox("va", 45.0, 50.0, 60.0, 60.0),
        WordBox("hop", 10.0, 70.0, 40.0, 80.0),
        WordBox("dong", 45.0, 70.0, 80.0, 80.0),
    )
    service = _service(tmp_path / "index.db", FakeEngine(boxes))
    code = service.preview(pdf, 1, ["HĐ.01.IB2500199354.09.270625"])
    assert code.match_count == 1
    phrase = service.preview(pdf, 1, ['"hop dong"'])
    assert phrase.match_count == 2
