"""Match kinds of the preview: highlight_kinds on page images, span_kinds on text units (M14-T07).

EXACT means the page word is the word typed (accents and case as typed); NORMALIZED means it
matched only after the accents were removed. The kinds run parallel to the highlights and spans.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest

from docsearch.domain.enums import FileKind
from docsearch.domain.preview import WordBox
from docsearch.domain.search_explain import MatchKind
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.extractors.docx import DocxExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.ocr.base import OcrSettings
from docsearch.services.preview import PreviewService
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from docsearch_testkit.docx_gen import generate_docx_set
from tests.preview_fixtures import make_scanned_pdf, make_text_pdf
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
PAGES = [["Hợp đồng thuê nhà"], ["không có từ cần tìm"], ["hop dong hopper"]]
SCAN_LINES = ["contract number forty two"]


class FakeEngine:
    """A word-box engine with fixed boxes (the OCR of the scanned page)."""

    name = "fake"

    def __init__(self, boxes: tuple[WordBox, ...]) -> None:
        self.boxes = boxes

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> Any:
        raise AssertionError("the preview must use ocr_words")

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        return self.boxes


def _service(db: Path, engine: Any = None) -> PreviewService:
    return PreviewService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=lambda: open_migrated_index(db),
        engine=engine,
    )


def _index(folder: Path, pdf: Path) -> Path:
    db = folder / "index.db"
    conn = open_index(folder)
    add_file(
        conn,
        pdf,
        kind=FileKind.PDF,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(number, "\n".join(lines)) for number, lines in enumerate(PAGES, 1)],
    )
    conn.close()
    return db


@pytest.fixture
def text_pdf(tmp_path: Path) -> tuple[Path, Path]:
    pdf = make_text_pdf(tmp_path / "hop_dong.pdf", PAGES)
    return pdf, _index(tmp_path, pdf)


def test_page_highlights_are_exact_when_typed_with_accents(text_pdf: tuple[Path, Path]) -> None:
    pdf, db = text_pdf
    preview = _service(db).preview(pdf, 1, ["Hợp đồng"])

    assert len(preview.highlights) == 2
    assert len(preview.highlight_kinds) == len(preview.highlights)
    assert preview.highlight_kinds == (MatchKind.EXACT, MatchKind.EXACT)


def test_page_highlights_are_normalized_when_the_accents_were_left_out(
    text_pdf: tuple[Path, Path],
) -> None:
    pdf, db = text_pdf
    preview = _service(db).preview(pdf, 3, ["hợp đồng"])

    assert len(preview.highlights) == len(preview.highlight_kinds) == 2
    assert preview.highlight_kinds == (MatchKind.NORMALIZED, MatchKind.NORMALIZED)


def test_scanned_page_phrase_is_normalized_when_a_box_is_not_typed(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    boxes = (
        WordBox("hop", 50.0, 80.0, 90.0, 100.0),
        WordBox("dong", 95.0, 80.0, 140.0, 100.0),
        WordBox("contract", 150.0, 80.0, 220.0, 100.0),
    )
    preview = _service(tmp_path / "index.db", FakeEngine(boxes)).preview(pdf, 1, ['"hợp đồng"'])

    assert len(preview.highlights) == len(preview.highlight_kinds) == 2
    assert preview.highlight_kinds == (MatchKind.NORMALIZED, MatchKind.NORMALIZED)


def test_scanned_page_single_word_is_exact_when_typed_exactly(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [SCAN_LINES])
    boxes = (
        WordBox("contract", 50.0, 80.0, 120.0, 100.0),
        WordBox("number", 125.0, 80.0, 180.0, 100.0),
    )
    preview = _service(tmp_path / "index.db", FakeEngine(boxes)).preview(pdf, 1, ["Contract"])

    assert preview.highlight_kinds == (MatchKind.EXACT,)


def test_text_unit_span_kinds_follow_the_typed_accents(tmp_path: Path) -> None:
    path = generate_docx_set(tmp_path / "docx", count=1)[0]
    unit = next(item for item in DocxExtractor().iter_pages(path) if item.text)
    word = next(
        (
            match.group(0)
            for match in re.finditer(r"[^\W\d_]{4,}", unit.text or "")
            if NORMALIZER.normalize_for_search(match.group(0)) != match.group(0).casefold()
        ),
        None,
    )
    assert word is not None, "the generated Word file has no accented word"
    service = _service(tmp_path / "index.db")

    exact = service.preview(path, unit.number, [word])
    folded = service.preview(path, unit.number, [NORMALIZER.normalize_for_search(word)])

    assert exact.span_kinds and len(exact.span_kinds) == len(exact.text_spans)
    assert set(exact.span_kinds) == {MatchKind.EXACT}
    assert folded.span_kinds and len(folded.span_kinds) == len(folded.text_spans)
    assert set(folded.span_kinds) == {MatchKind.NORMALIZED}
