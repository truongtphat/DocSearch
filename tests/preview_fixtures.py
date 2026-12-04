"""Synthetic PDFs for the page preview tests (M5-T04). All text here is invented.

``make_text_pdf`` writes pages with a text layer (Vietnamese diacritics included, in the built-in
"notos" font). ``make_scanned_pdf`` writes the same text as one picture per page, so the page has
no text layer, like a scan. Both take the lines of each page and optional page rotations.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pymupdf

FONT_NAME = "notos"
FONT_SIZE = 14.0
LINE_STEP = 30.0
FIRST_BASELINE = 100.0
LEFT = 50.0
PAGE_WIDTH = 300.0
PAGE_HEIGHT = 400.0
SCAN_DPI = 200


def _draw_lines(page: pymupdf.Page, lines: Sequence[str]) -> None:
    font = pymupdf.Font(FONT_NAME)
    page.insert_font(fontname=FONT_NAME, fontbuffer=font.buffer)
    for index, line in enumerate(lines):
        baseline = FIRST_BASELINE + index * LINE_STEP
        page.insert_text(
            (LEFT, baseline), line, fontname=FONT_NAME, fontsize=FONT_SIZE, color=(0, 0, 0)
        )


def make_text_pdf(
    path: Path, pages: Sequence[Sequence[str]], rotations: Sequence[int] | None = None
) -> Path:
    """Write a PDF whose pages have a text layer with ``pages[i]`` lines; returns ``path``."""
    doc = pymupdf.open()
    for index, lines in enumerate(pages):
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        _draw_lines(page, lines)
        if rotations is not None:
            page.set_rotation(rotations[index])
    doc.save(path)
    doc.close()
    return path


def make_scanned_pdf(path: Path, pages: Sequence[Sequence[str]]) -> Path:
    """Write a PDF whose pages are pictures of the lines (no text layer); returns ``path``."""
    doc = pymupdf.open()
    for lines in pages:
        source = pymupdf.open()
        source_page = source.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        _draw_lines(source_page, lines)
        picture = source_page.get_pixmap(dpi=SCAN_DPI, alpha=False).tobytes("png")
        source.close()
        page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
        page.insert_image(page.rect, stream=picture)
    doc.save(path)
    doc.close()
    return path
