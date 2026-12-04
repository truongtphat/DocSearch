"""PDF page previewer (M5-T04): PNG at the asked width, word rectangles on the page, rotation.

The word rectangles are checked against PyMuPDF's own ``search_for`` (the same words, one px of
tolerance). On a rotated page ``search_for`` gives the unrotated rectangle, so the expected value
is mapped with ``rotation_matrix`` first, as the previewer does.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pymupdf
import pytest

from docsearch.common.errors import CorruptFileError
from docsearch.domain.preview import WordBox
from docsearch.extractors.preview_pdf import PdfPagePreviewer
from tests.preview_fixtures import make_scanned_pdf, make_text_pdf

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
TOLERANCE_PT = 1.0
LINES = ["Hợp đồng thuê nhà", "alpha beta hop"]


def _close(box: WordBox, rect: pymupdf.Rect) -> bool:
    return (
        abs(box.x0 - rect.x0) <= TOLERANCE_PT
        and abs(box.y0 - rect.y0) <= TOLERANCE_PT
        and abs(box.x1 - rect.x1) <= TOLERANCE_PT
        and abs(box.y1 - rect.y1) <= TOLERANCE_PT
    )


def _words_named(words: tuple[WordBox, ...], text: str) -> list[WordBox]:
    return [word for word in words if word.text.lower() == text]


def test_render_returns_png_at_the_asked_width(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "a.pdf", [LINES])
    render = PdfPagePreviewer().render(pdf, 1, 600)
    assert render.png.startswith(PNG_SIGNATURE)
    assert pymupdf.Pixmap(render.png).width == 600
    assert (render.width_pt, render.height_pt) == (300.0, 400.0)


def test_page_count_is_the_number_of_pages(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "b.pdf", [LINES, ["second page"]])
    assert PdfPagePreviewer().page_count(pdf) == 2


def test_word_rectangles_match_search_for(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "c.pdf", [LINES])
    render = PdfPagePreviewer().render(pdf, 1, 900)
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        expected = page.search_for("hop") + page.search_for("Hợp")
    found = _words_named(render.words, "hop") + _words_named(render.words, "hợp")
    assert len(found) == len(expected) == 2
    for rect in expected:
        assert any(_close(box, rect) for box in found)


def test_word_rectangles_follow_a_rotated_page(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "d.pdf", [LINES], rotations=[90])
    render = PdfPagePreviewer().render(pdf, 1, 900)
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        expected = [rect * page.rotation_matrix for rect in page.search_for("hop")]
    assert (render.width_pt, render.height_pt) == (400.0, 300.0)
    found = _words_named(render.words, "hop")
    assert len(found) == len(expected) == 1
    for rect in expected:
        assert any(_close(box, rect) for box in found)
    for box in render.words:
        assert 0 <= box.x0 <= box.x1 <= render.width_pt
        assert 0 <= box.y0 <= box.y1 <= render.height_pt


def test_scanned_page_has_a_picture_and_no_words(tmp_path: Path) -> None:
    pdf = make_scanned_pdf(tmp_path / "e.pdf", [LINES])
    render = PdfPagePreviewer().render(pdf, 1, 600)
    assert render.png.startswith(PNG_SIGNATURE)
    assert render.words == ()


def test_render_never_changes_the_file(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "f.pdf", [LINES])
    before = hashlib.sha256(pdf.read_bytes()).hexdigest()
    PdfPagePreviewer().render(pdf, 1, 600)
    assert hashlib.sha256(pdf.read_bytes()).hexdigest() == before


def test_page_outside_the_file_is_a_corrupt_file_error(tmp_path: Path) -> None:
    pdf = make_text_pdf(tmp_path / "g.pdf", [LINES])
    with pytest.raises(CorruptFileError):
        PdfPagePreviewer().render(pdf, 5, 600)
