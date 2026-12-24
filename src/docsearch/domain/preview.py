"""Plain values of the page preview (M5-T04): word boxes, highlights and rendered pages.

Coordinates of ``WordBox`` are points in the page's own space (the same space as PyMuPDF's
``page.rect``, after rotation). ``Highlight`` is a fraction of the page, so the GUI can scale it
to any zoom without knowing the DPI.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class WordBox:
    """One word with its rectangle in points (origin top left, as ``page.rect``).

    Attributes:
        text: The word as the page or the OCR engine gives it (original form, with accents).
        x0, y0, x1, y1: Corners of the word's rectangle in points.
        confidence: OCR confidence of the word, 0-100; ``None`` when not measured (a text layer,
            or an engine that cannot say). Added by M15-T12.
    """

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    confidence: float | None = None


@dataclass(frozen=True, slots=True)
class Highlight:
    """A rectangle on a page image, as fractions 0..1 of the page width and height."""

    x0: float
    y0: float
    x1: float
    y1: float


@dataclass(frozen=True, slots=True)
class PageRender:
    """A page rendered to PNG, with the page size it was rendered from and its text-layer words.

    Attributes:
        png: The page image, PNG bytes.
        width_pt: Page width in points (after rotation).
        height_pt: Page height in points (after rotation).
        words: Words of the text layer; empty for a scanned page without a text layer.
    """

    png: bytes
    width_pt: float
    height_pt: float
    words: tuple[WordBox, ...]
