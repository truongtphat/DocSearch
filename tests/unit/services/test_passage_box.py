"""A field with its own box is marked with that box, with no search and no OCR (M15-T27).

The field comes from the invoice reader: it has a box as fractions of the page and no text span.
The index is never asked and the OCR engine is never called.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from docsearch.domain.document_fields import FieldLevel, ReadField
from docsearch.domain.preview import Highlight, WordBox
from docsearch.domain.search_explain import MatchKind
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.ocr.base import OcrSettings
from docsearch.services.passage import PassageService
from docsearch.text import languages
from docsearch.text.normalize import Normalizer
from tests.preview_fixtures import make_scanned_pdf, make_text_pdf

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
BOX = Highlight(0.1, 0.2, 0.4, 0.3)


class ForbiddenEngine:
    """An OCR engine that must never be asked for words."""

    name = "forbidden"

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> Any:
        raise AssertionError("a boxed field needs no OCR")

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        raise AssertionError("a boxed field needs no OCR")


def _no_index() -> Any:
    raise AssertionError("a boxed field needs no index query")


def _service(engine: Any = None) -> PassageService:
    return PassageService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=_no_index,
        engine=engine if engine is not None else ForbiddenEngine(),
    )


def _boxed(raw: str, *, page: int = 1) -> ReadField:
    return ReadField(
        name="total",
        raw=raw,
        value=raw,
        page=page,
        level=FieldLevel.SURE,
        span=None,
        box=BOX,
    )


def test_a_text_page_marks_exactly_the_box_of_the_field(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "text.pdf", [["hop dong", "alpha beta"]])

    preview = _service().show(pdf, _boxed("text that is not on the page"))

    assert (preview.match_count, preview.highlights) == (1, (BOX,))
    assert preview.highlight_kinds == (MatchKind.EXACT,)
    assert preview.image_png is not None


def test_a_scanned_page_marks_the_box_and_never_calls_the_engine(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [["so tien 100"]])

    preview = _service().show(pdf, _boxed("so tien"))

    assert (preview.match_count, preview.highlights) == (1, (BOX,))


def test_the_box_is_on_the_page_it_names(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "two.pdf", [["page one"], ["page two"]])

    preview = _service().show(pdf, _boxed("page two", page=2))

    assert (preview.match_count, preview.unit_count, preview.highlights) == (1, 2, (BOX,))
