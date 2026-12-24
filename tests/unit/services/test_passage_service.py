"""PassageService (M15-T24) on synthetic files and a seeded index: the run that is marked.

Each line of rule 3 has a test with an exact expected result. The index is seeded with the same
page text as the PDF on disk, as the indexer stores it. Scans use a fake word-box engine with known
boxes. The Word layout uses a fake PDF maker that writes prepared pages.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

import pymupdf
import pytest

from docsearch.domain.document_fields import FieldLevel, ReadField, TextSpan
from docsearch.domain.enums import FileKind
from docsearch.domain.preview import Highlight, WordBox
from docsearch.domain.search_explain import MatchKind
from docsearch.extractors import builtin_previewers, builtin_registry
from docsearch.extractors.docx import DocxExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.ocr.base import OcrError, OcrSettings
from docsearch.platform.office_convert import ConversionError
from docsearch.services.passage import PassageService
from docsearch.services.preview_cache import PreviewCache
from docsearch.services.preview_errors import PreviewError, PreviewMissingError
from docsearch.services.preview_layout import WordLayout
from docsearch.text import languages
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch_testkit.docx_gen import generate_docx_set
from tests.preview_fixtures import make_scanned_pdf, make_text_pdf
from tests.unit.search._index_seed import add_file, local_ns, make_page, open_index

NORMALIZER = Normalizer(languages.builtin_registry().enabled(("vi", "en")))
PAGE_WIDTH = 300.0
PAGE_HEIGHT = 400.0
TOLERANCE = 0.005


class FakeEngine:
    """A word-box engine that returns fixed boxes for any page."""

    name = "fake"

    def __init__(self, boxes: tuple[WordBox, ...]) -> None:
        self.boxes = boxes

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> Any:
        raise AssertionError("the passage must use ocr_words, not ocr_page")

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        return self.boxes


class LayoutMaker:
    """A PDF maker that writes the prepared pages, or fails with ``error``."""

    def __init__(
        self,
        pages: list[list[str]],
        *,
        error: Exception | None = None,
        available: bool = True,
    ) -> None:
        self.pages = pages
        self.error = error
        self.available = available

    def is_available(self) -> bool:
        return self.available

    def convert_to_pdf(self, source: Path, target: Path) -> None:
        if self.error is not None:
            raise self.error
        make_text_pdf(target, self.pages)


def _field(raw: str, *, page: int = 1, span: tuple[int, int] | None = None) -> ReadField:
    """A read field; without a span it has a box, as the reader gives it."""
    return ReadField(
        name="party_name",
        raw=raw,
        value=raw,
        page=page,
        level=FieldLevel.SURE,
        span=None if span is None else TextSpan(*span),
        box=None if span is not None else Highlight(0.1, 0.1, 0.4, 0.2),
    )


def _service(db: Path, engine: Any = None, **extra: Any) -> PassageService:
    return PassageService(
        extractors=builtin_registry(),
        previewers=builtin_previewers(),
        normalizer=NORMALIZER,
        connect=lambda: open_migrated_index(db),
        engine=engine,
        **extra,
    )


def _index(
    folder: Path, path: Path, kind: FileKind, units: Sequence[str], *, first: int = 1
) -> Path:
    """Index ``path`` with one stored unit per text in ``units``, numbered from ``first``."""
    conn = open_index(folder)
    add_file(
        conn,
        path,
        kind=kind,
        mtime_ns=local_ns(2024, 2, 1),
        pages=[make_page(number, text) for number, text in enumerate(units, first)],
    )
    conn.close()
    return folder / "index.db"


def _rect(pdf: Path, word: str, occurrence: int = 0) -> tuple[float, float, float, float]:
    """The rectangle of the ``occurrence``-th word on page 1, as fractions of the page."""
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        rect = page.search_for(word)[occurrence]
        width, height = page.rect.width, page.rect.height
    return rect.x0 / width, rect.y0 / height, rect.x1 / width, rect.y1 / height


def _assert_at(highlight: Highlight, rect: tuple[float, float, float, float]) -> None:
    got = (highlight.x0, highlight.y0, highlight.x1, highlight.y1)
    for value, want in zip(got, rect, strict=True):
        assert abs(value - want) <= TOLERANCE


@pytest.fixture
def two_runs(tmp_path: Path) -> Iterator[tuple[Path, Path]]:
    """A text page with the passage twice, one per line, and its index. Yields (pdf, db)."""
    pdf = make_text_pdf(tmp_path / "two.pdf", [["hop dong", "hop dong"]])
    yield pdf, _index(tmp_path, pdf, FileKind.PDF, ["hop dong\nhop dong"])


# --- rule 3, one line each ---------------------------------------------------------------------


def test_rule3_one_run_on_the_page_is_marked(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "one.pdf", [["Hợp đồng thuê nhà", "alpha beta"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["Hợp đồng thuê nhà\nalpha beta"])
    preview = _service(db).show(pdf, _field("Hợp đồng", span=(0, 8)))
    assert preview.match_count == 1
    assert len(preview.highlights) == 2
    _assert_at(preview.highlights[0], _rect(pdf, "Hợp"))
    _assert_at(preview.highlights[1], _rect(pdf, "đồng"))


def test_rule3_same_number_of_runs_marks_the_run_of_the_span(two_runs: tuple[Path, Path]) -> None:
    pdf, db = two_runs
    preview = _service(db).show(pdf, _field("hop dong", span=(9, 17)))
    assert preview.match_count == 1
    _assert_at(preview.highlights[0], _rect(pdf, "hop", occurrence=1))
    _assert_at(preview.highlights[1], _rect(pdf, "dong", occurrence=1))


def test_rule3_same_number_of_runs_marks_the_first_run_for_a_span_at_the_start(
    two_runs: tuple[Path, Path],
) -> None:
    pdf, db = two_runs
    preview = _service(db).show(pdf, _field("hop dong", span=(0, 8)))
    assert preview.match_count == 1
    _assert_at(preview.highlights[0], _rect(pdf, "hop", occurrence=0))


def test_rule3_different_number_of_runs_gives_no_mark(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "two.pdf", [["hop dong", "hop dong"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["hop dong"])
    preview = _service(db).show(pdf, _field("hop dong", span=(0, 8)))
    assert (preview.match_count, preview.highlights) == (0, ())


def test_no_span_and_several_runs_marks_the_box_of_the_field(two_runs: tuple[Path, Path]) -> None:
    """The box says which run it is (M15-T27); before, the runs were ambiguous and unmarked."""
    pdf, db = two_runs
    field = _field("hop dong")
    preview = _service(db).show(pdf, field)
    assert (preview.match_count, preview.highlights) == (1, (field.box,))


def test_rule3_no_span_and_one_run_is_marked(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "one.pdf", [["hop dong"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["hop dong"])
    preview = _service(db).show(pdf, _field("hop dong"))
    assert preview.match_count == 1


def test_rule3_page_not_in_the_index_with_one_run_is_marked(tmp_path: Path) -> None:
    """The index holds page 2 only: page 1 is not in it, so nothing is stored for it."""
    pdf = make_text_pdf(tmp_path / "one.pdf", [["hop dong"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["unrelated"], first=2)
    preview = _service(db).show(pdf, _field("hop dong", span=(0, 8)))
    assert preview.match_count == 1


def test_rule3_page_not_in_the_index_with_several_runs_gives_no_mark(
    tmp_path: Path,
) -> None:
    pdf = make_text_pdf(tmp_path / "two.pdf", [["hop dong", "hop dong"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["unrelated"], first=2)
    preview = _service(db).show(pdf, _field("hop dong", span=(9, 17)))
    assert (preview.match_count, preview.highlights) == (0, ())


# --- the marked share and the match count -------------------------------------------------------


def test_match_count_is_one_per_run_and_every_highlight_is_exact(
    tmp_path: Path,
) -> None:
    pdf = make_text_pdf(tmp_path / "one.pdf", [["Hợp đồng thuê nhà"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["Hợp đồng thuê nhà"])
    preview = _service(db).show(pdf, _field("Hợp đồng", span=(0, 8)))
    assert preview.match_count == 1
    assert preview.highlight_kinds == (MatchKind.EXACT, MatchKind.EXACT)


def test_the_page_image_is_a_png_and_the_text_is_not_returned(two_runs: tuple[Path, Path]) -> None:
    pdf, db = two_runs
    preview = _service(db).show(pdf, _field("hop dong", span=(0, 8)))
    assert preview.image_png is not None
    assert preview.image_png.startswith(b"\x89PNG")
    assert preview.text is None


def test_missing_file_is_reported_as_missing(tmp_path: Path) -> None:
    with pytest.raises(PreviewMissingError):
        _service(tmp_path / "index.db").show(tmp_path / "gone.pdf", _field("x", span=(0, 1)))


def test_page_outside_the_file_is_a_preview_error(two_runs: tuple[Path, Path]) -> None:
    pdf, db = two_runs
    with pytest.raises(PreviewError):
        _service(db).show(pdf, _field("hop dong", page=9, span=(0, 8)))


# --- rule 2: scanned pages and word boxes -------------------------------------------------------


def test_scanned_page_marks_the_boxes_of_the_run(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [["contract"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["hop dong x"])
    boxes = (
        WordBox("hop", 10.0, 10.0, 40.0, 20.0),
        WordBox("dong", 45.0, 10.0, 80.0, 20.0),
        WordBox("x", 85.0, 10.0, 95.0, 20.0),
    )
    preview = _service(db, FakeEngine(boxes)).show(pdf, _field("hop dong", span=(0, 8)))
    assert preview.match_count == 1
    assert len(preview.highlights) == 2
    _assert_at(
        preview.highlights[0],
        (10 / PAGE_WIDTH, 10 / PAGE_HEIGHT, 40 / PAGE_WIDTH, 20 / PAGE_HEIGHT),
    )


def test_a_run_that_ends_inside_a_box_is_not_marked(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [["contract"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["so hop dong"])
    boxes = (WordBox("so hop", 10.0, 10.0, 60.0, 20.0), WordBox("dong", 65.0, 10.0, 90.0, 20.0))
    preview = _service(db, FakeEngine(boxes)).show(pdf, _field("hop dong", span=(3, 11)))
    assert (preview.match_count, preview.highlights) == (0, ())


def test_a_box_holding_the_whole_run_is_marked(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [["contract"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["hop dong so"])
    boxes = (WordBox("hop dong", 10.0, 10.0, 60.0, 20.0), WordBox("so", 65.0, 10.0, 90.0, 20.0))
    preview = _service(db, FakeEngine(boxes)).show(pdf, _field("hop dong", span=(0, 8)))
    assert preview.match_count == 1
    assert len(preview.highlights) == 1


# --- Word files: as text, and on their layout pages ----------------------------------------------


_WHOLE_WORD = re.compile(r"(?<!\w)[^\W\d_]{4,}(?!\w)")


@pytest.fixture
def docx_word(tmp_path: Path) -> Iterator[tuple[Path, Path, int, re.Match[str]]]:
    """A synthetic .docx indexed with its real sections, and a whole word in one of them.

    Yields ``(docx, index db, section number, match of the word)``.
    """
    path = generate_docx_set(tmp_path / "docx", count=1)[0]
    units = list(DocxExtractor().iter_pages(path))
    unit = next(item for item in units if item.text)
    word = next(_WHOLE_WORD.finditer(unit.text or ""))
    db = _index(tmp_path, path, FileKind.DOCX, [item.text or "" for item in units])
    yield path, db, unit.number, word


def test_word_file_as_text_marks_the_span_of_its_run(
    docx_word: tuple[Path, Path, int, re.Match[str]], tmp_path: Path
) -> None:
    path, db, number, word = docx_word
    text = next(item.text for item in DocxExtractor().iter_pages(path) if item.number == number)
    field = _field(word.group(0), page=number, span=word.span())
    preview = _service(db).show(path, field)
    assert preview.image_png is None
    assert preview.text == to_nfc(text or "")
    assert preview.text_spans == (word.span(),)
    assert preview.match_count == 1
    assert preview.layout_note is False


def test_word_file_with_a_run_not_in_its_text_gives_no_mark(
    docx_word: tuple[Path, Path, int, re.Match[str]],
) -> None:
    path, db, number, _ = docx_word
    preview = _service(db).show(path, _field("zzzz", page=number, span=(0, 4)))
    assert (preview.match_count, preview.text_spans) == (0, ())


def _layout_service(db: Path, cache: Path, maker: LayoutMaker) -> PassageService:
    return _service(db, word_layout=WordLayout(PreviewCache(cache), maker))


@pytest.fixture
def word_units(tmp_path: Path) -> Iterator[tuple[Path, Path]]:
    """A .docx indexed as three sections, the second without the passage. Yields (docx, db)."""
    path = generate_docx_set(tmp_path / "docx", count=1)[0]
    units = ["hop dong mot", "khong co tu", "hop dong hai"]
    yield path, _index(tmp_path, path, FileKind.DOCX, units)


def test_word_layout_marks_the_run_on_the_layout_page_that_holds_it(
    word_units: tuple[Path, Path], tmp_path: Path
) -> None:
    path, db = word_units
    maker = LayoutMaker([["Hợp đồng số một"], ["trang hai"], ["Hợp đồng số hai"]])
    field = _field("Hợp đồng", page=3, span=(0, 8))
    preview = _layout_service(db, tmp_path / "cache", maker).show(path, field)
    assert preview.layout_page == 3
    assert preview.layout_page_count == 3
    assert preview.unit_count == 3
    assert preview.match_count == 1
    assert len(preview.highlights) == 2


def test_word_layout_with_other_totals_gives_no_mark_and_page_one(
    word_units: tuple[Path, Path], tmp_path: Path
) -> None:
    path, db = word_units
    maker = LayoutMaker([["Hợp đồng số một"], ["trang hai"], ["khac"]])
    field = _field("Hợp đồng", page=3, span=(0, 8))
    preview = _layout_service(db, tmp_path / "cache", maker).show(path, field)
    assert preview.layout_page == 1
    assert (preview.match_count, preview.highlights) == (0, ())


def test_word_layout_that_cannot_be_made_shows_the_text_with_a_note(
    docx_word: tuple[Path, Path, int, re.Match[str]], tmp_path: Path
) -> None:
    path, db, number, word = docx_word
    maker = LayoutMaker([], available=False)
    field = _field(word.group(0), page=number, span=word.span())
    preview = _layout_service(db, tmp_path / "cache", maker).show(path, field)
    assert preview.layout_note is True
    assert preview.layout_page is None
    assert preview.image_png is None
    assert preview.text_spans == (word.span(),)


def test_word_layout_conversion_error_shows_the_text_with_a_note(
    docx_word: tuple[Path, Path, int, re.Match[str]], tmp_path: Path
) -> None:
    path, db, number, word = docx_word
    maker = LayoutMaker([], error=ConversionError("Word could not convert the file"))
    field = _field(word.group(0), page=number, span=word.span())
    preview = _layout_service(db, tmp_path / "cache", maker).show(path, field)
    assert preview.layout_note is True


def test_previews_never_change_the_original(word_units: tuple[Path, Path], tmp_path: Path) -> None:
    path, db = word_units
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    maker = LayoutMaker([["Hợp đồng số một"], ["trang hai"], ["Hợp đồng số hai"]])
    _layout_service(db, tmp_path / "cache", maker).show(
        path, _field("Hợp đồng", page=3, span=(0, 8))
    )
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before


def test_a_scan_error_is_raised_not_hidden(tmp_path: Path) -> None:
    class FailingEngine(FakeEngine):
        def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
            raise OcrError("OCR failed on page 1")

    pdf = make_scanned_pdf(tmp_path / "scan.pdf", [["contract"]])
    db = _index(tmp_path, pdf, FileKind.PDF, ["hop dong"])
    with pytest.raises(OcrError):
        _service(db, FailingEngine(())).show(pdf, _field("hop dong", span=(0, 8)))
