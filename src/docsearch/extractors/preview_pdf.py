# PyMuPDF renders the page; its stubs are untyped, so mypy reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""PDF page previewer: renders one page to PNG and lists the words of its text layer (M5-T04).

The PDF is opened read-only through ``open_pdf`` and closed in ``finally``. One page is rendered
per call, and its pixmap is released when the PNG bytes exist. A scanned page has no text layer:
its words come from OCR in the service, not from here (``extractors`` never imports ``ocr``).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pymupdf

from docsearch.common.errors import CorruptFileError
from docsearch.domain.enums import FileKind
from docsearch.domain.preview import PageRender, WordBox
from docsearch.extractors.pdf_classify import open_pdf

# Index of the word text in a ``get_text("words")`` row: x0, y0, x1, y1, word, block, line, word.
WORD_TEXT_INDEX = 4


class PdfPagePreviewer:
    """Renders PDF pages for the preview. Constructor-free; holds no state."""

    kind: FileKind = FileKind.PDF

    def page_count(self, path: Path) -> int:
        """Number of pages of the PDF at ``path``."""
        doc = open_pdf(path)
        try:
            count: int = doc.page_count
            return count
        finally:
            doc.close()

    def render(self, path: Path, unit_number: int, width_px: int) -> PageRender:
        """Render page ``unit_number`` (1-based) ``width_px`` pixels wide, with its text words.

        Raises ``EncryptedFileError`` or ``CorruptFileError`` (see ``open_pdf``) and
        ``CorruptFileError`` for a page that cannot be loaded or rendered.
        """
        doc = open_pdf(path)
        try:
            page = _load_page(doc, unit_number, path)
            return _render_page(page, width_px, path)
        finally:
            doc.close()


def _load_page(doc: Any, unit_number: int, path: Path) -> pymupdf.Page:
    try:
        page: pymupdf.Page = doc.load_page(unit_number - 1)
    except (RuntimeError, ValueError) as exc:  # PyMuPDF: damaged page or page not in file
        raise CorruptFileError(f"PDF page {unit_number} cannot be read", path=path) from exc
    return page


def _render_page(page: pymupdf.Page, width_px: int, path: Path) -> PageRender:
    rect = page.rect
    if rect.width <= 0 or rect.height <= 0:
        raise CorruptFileError("PDF page has no size", path=path)
    try:
        zoom = width_px / rect.width
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        png: bytes = pixmap.tobytes("png")
        words = _text_words(page)
    except RuntimeError as exc:  # PyMuPDF raises RuntimeError for damaged pages
        raise CorruptFileError("PDF page cannot be rendered", path=path) from exc
    return PageRender(
        png=png, width_pt=float(rect.width), height_pt=float(rect.height), words=words
    )


def _text_words(page: pymupdf.Page) -> tuple[WordBox, ...]:
    """The words of the text layer in points, in the displayed (rotated) page space.

    PyMuPDF gives word rectangles in the unrotated page; ``rotation_matrix`` maps them onto the
    space of ``page.rect`` and of the rendered image, which is what the highlights are drawn in.
    """
    matrix = page.rotation_matrix
    boxes: list[WordBox] = []
    for row in page.get_text("words"):
        rect = pymupdf.Rect(row[0], row[1], row[2], row[3]) * matrix
        boxes.append(
            WordBox(
                text=str(row[WORD_TEXT_INDEX]),
                x0=float(rect.x0),
                y0=float(rect.y0),
                x1=float(rect.x1),
                y1=float(rect.y1),
            )
        )
    return tuple(boxes)
