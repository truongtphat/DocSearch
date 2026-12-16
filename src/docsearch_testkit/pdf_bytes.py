# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Byte-identical PDF writing for the test-data generators (M12-T07, M13-T02).

``text_pdf_bytes`` draws one line per call with an embedded font; ``scan_pdf_bytes`` draws the
same lines large and keeps them as a 300 dpi picture (image-only PDF). Both end in ``save_pdf``:
fixed metadata dates, and the random optional trailer ID that PyMuPDF writes is removed, so the
same input always gives the same bytes. Content is never logged.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

import pymupdf

from docsearch.text.normalize import to_nfc

__all__ = ["BODY_PT", "METADATA", "PAGE_RECT", "save_pdf", "scan_pdf_bytes", "text_pdf_bytes"]

FONT_NAME: Final = "notos"
PAGE_RECT: Final = pymupdf.paper_rect("a4")
MARGIN: Final = 56
FIRST_BASELINE: Final = 100
BODY_PT: Final = 11
SCAN_PT: Final = 18
SCAN_DPI: Final = 300
METADATA: Final[dict[str, str]] = {
    "producer": "docsearch_testkit",
    "creationDate": "D:20240101000000",
    "modDate": "D:20240101000000",
}
# The optional trailer ID array: strings are hex ``<...>`` or literal ``(...)``, any number.
_ID_PATTERN: Final = re.compile(rb"/ID\s*\[(?:\s*(?:<[0-9A-Fa-f]*>|\((?:\\.|[^\\()])*\)))*\s*\]")


def save_pdf(doc: pymupdf.Document) -> bytes:
    """Fix the metadata, serialise without the random trailer ID, and close the document.

    The ID sits in the trailer, after every object and the cross-reference table, so removing
    it changes no offset. The ID is optional in a PDF.
    """
    try:
        doc.set_metadata(METADATA)
        return _ID_PATTERN.sub(b"", bytes(doc.tobytes(garbage=3, deflate=True)))
    finally:
        doc.close()


def text_pdf_bytes(pages: Sequence[Sequence[str]], size: float = BODY_PT) -> bytes:
    """A text PDF: one line per ``insert_text`` call, pages of A4 size, text in NFC."""
    doc = pymupdf.open()
    font = pymupdf.Font(FONT_NAME)
    step = size * 1.5
    for lines in pages:
        page = doc.new_page(width=PAGE_RECT.width, height=PAGE_RECT.height)
        page.insert_font(fontname=FONT_NAME, fontbuffer=font.buffer)
        for index, line in enumerate(lines):
            baseline = FIRST_BASELINE + index * step
            _draw_line(page, baseline, to_nfc(line), font, size)
    return save_pdf(doc)


def _draw_line(
    page: pymupdf.Page, baseline: float, text: str, font: pymupdf.Font, size: float
) -> None:
    """Draw one line; lines are never wrapped, so a line wider than the page is an error."""
    if font.text_length(text, fontsize=size) > PAGE_RECT.width - 2 * MARGIN:
        raise ValueError("line is wider than the printable area")
    page.insert_text((MARGIN, baseline), text, fontname=FONT_NAME, fontsize=size)


def scan_pdf_bytes(lines: Sequence[str]) -> bytes:
    """An image-only PDF: the large-type lines are drawn and kept as a 300 dpi picture."""
    text_doc = pymupdf.open(stream=text_pdf_bytes([lines], SCAN_PT), filetype="pdf")
    try:
        pix = text_doc[0].get_pixmap(dpi=SCAN_DPI, colorspace=pymupdf.csGRAY)
        picture = bytes(pix.tobytes("png"))
    finally:
        text_doc.close()
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_RECT.width, height=PAGE_RECT.height)
    page.insert_image(page.rect, stream=picture)
    return save_pdf(doc)
