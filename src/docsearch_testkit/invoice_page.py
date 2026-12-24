"""Pages of the synthetic invoices (M15-T19): placed texts, rules and boxes, drawn to PDF.

A page is a list of texts placed at a baseline, each with the fields whose passage it holds,
and of rules (lines and boxes). ``PageBuilder`` refuses a field whose passage is not in its
text, a text or box outside the margins, and two texts that overlap, so the text layer and the
truth cannot drift apart. Each text is one line; a name or address that must wrap is placed as
several texts. ``pages_pdf`` draws with the embedded font of ``pdf_bytes`` and gives the bytes
through ``save_pdf``, so the same pages always give the same bytes. Content is never logged.
"""

# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from typing import Final

import pymupdf

from docsearch.domain.document_fields import FieldValue
from docsearch.text.normalize import to_nfc
from docsearch_testkit.pdf_bytes import FONT_NAME, MARGIN, PAGE_RECT, save_pdf

BODY_PT: Final = 10.0
ASCENT: Final = 1.1
DESCENT: Final = 0.3
LINE_PT: Final = 0.8
INK: Final = (0.0, 0.0, 0.0)


@dataclass(frozen=True, slots=True)
class FieldPiece:
    """A field whose passage is in a placed text: name, typed value, passage and index."""

    name: str
    value: FieldValue
    raw: str
    index: int = 0


@dataclass(frozen=True, slots=True)
class PlacedText:
    """One line of text at ``x`` on the baseline ``baseline``; ``width`` is measured."""

    x: float
    baseline: float
    size: float
    text: str
    width: float
    fields: tuple[FieldPiece, ...]

    @property
    def top(self) -> float:
        """Top of the line box (above the baseline)."""
        return self.baseline - self.size * ASCENT

    @property
    def bottom(self) -> float:
        """Bottom of the line box (below the baseline)."""
        return self.baseline + self.size * DESCENT

    @property
    def right(self) -> float:
        """Right end of the line."""
        return self.x + self.width


@dataclass(frozen=True, slots=True)
class Rule:
    """A horizontal line (``boxed`` False, y0 equals y1) or a rectangle (``boxed`` True)."""

    x0: float
    y0: float
    x1: float
    y1: float
    boxed: bool


@dataclass(frozen=True, slots=True)
class PageDraft:
    """One finished page: its texts and its rules, in drawing order."""

    texts: tuple[PlacedText, ...]
    rules: tuple[Rule, ...]


@cache
def _font() -> pymupdf.Font:
    return pymupdf.Font(FONT_NAME)


def text_width(text: str, size: float) -> float:
    """Width of ``text`` in points with the embedded font."""
    return float(_font().text_length(text, fontsize=size))


def fitting_size(text: str, width: float, start: float, smallest: float = 7.0) -> float:
    """The largest size, from ``start`` down in half points, at which ``text`` fits ``width``."""
    size = start
    while size > smallest and text_width(text, size) > width:
        size -= 0.5
    return size


def _outside_margins(left: float, top: float, right: float, bottom: float) -> bool:
    return (
        left < MARGIN
        or top < MARGIN
        or right > PAGE_RECT.width - MARGIN
        or bottom > PAGE_RECT.height - MARGIN
    )


def _overlaps(first: PlacedText, second: PlacedText) -> bool:
    return (
        first.x < second.right
        and second.x < first.right
        and first.top < second.bottom
        and second.top < first.bottom
    )


class PageBuilder:
    """Collects the texts and rules of one page; ``build`` gives the finished page."""

    def __init__(self) -> None:
        self._texts: list[PlacedText] = []
        self._rules: list[Rule] = []

    def text(
        self, x: float, baseline: float, text: str, *fields: FieldPiece, size: float = BODY_PT
    ) -> None:
        """Place one line of text; the passage of each field must be in it."""
        clean = to_nfc(text)
        if not clean.strip():
            raise ValueError("a text must not be blank")
        for piece in fields:
            if piece.raw not in clean:
                raise ValueError(f"passage of field {piece.name!r} is not in its text")
        placed = PlacedText(x, baseline, size, clean, text_width(clean, size), tuple(fields))
        if _outside_margins(placed.x, placed.top, placed.right, placed.bottom):
            raise ValueError("a text is outside the page margins")
        if any(_overlaps(placed, other) for other in self._texts):
            raise ValueError("two texts overlap")
        self._texts.append(placed)

    def box(self, x0: float, top: float, x1: float, bottom: float) -> None:
        """Draw a rectangle; its corners must be ordered and inside the margins."""
        self._add_rule(Rule(x0, top, x1, bottom, boxed=True))

    def rule(self, x0: float, y: float, x1: float) -> None:
        """Draw a horizontal line from ``x0`` to ``x1`` at height ``y``."""
        self._add_rule(Rule(x0, y, x1, y, boxed=False))

    def vertical(self, x: float, top: float, bottom: float) -> None:
        """Draw a vertical line at ``x`` from ``top`` down to ``bottom``."""
        self._add_rule(Rule(x, top, x, bottom, boxed=False))

    def _add_rule(self, rule: Rule) -> None:
        if rule.x0 > rule.x1 or rule.y0 > rule.y1:
            raise ValueError("a rule must run from its first corner to its second")
        if _outside_margins(rule.x0, rule.y0, rule.x1, rule.y1):
            raise ValueError("a rule is outside the page margins")
        self._rules.append(rule)

    def build(self) -> PageDraft:
        """Return the finished page; a page has at least one text."""
        if not self._texts:
            raise ValueError("a page needs at least one text")
        return PageDraft(tuple(self._texts), tuple(self._rules))


def _draw_rule(page: pymupdf.Page, rule: Rule) -> None:
    if rule.boxed:
        rect = pymupdf.Rect(rule.x0, rule.y0, rule.x1, rule.y1)
        page.draw_rect(rect, color=INK, width=LINE_PT)
    else:
        start = pymupdf.Point(rule.x0, rule.y0)
        end = pymupdf.Point(rule.x1, rule.y1)
        page.draw_line(start, end, color=INK, width=LINE_PT)


def _write_texts(page: pymupdf.Page, texts: Sequence[PlacedText]) -> None:
    """All texts of a page in one writer: one font embedding per page, not per line."""
    writer = pymupdf.TextWriter(page.rect)
    font = _font()
    for placed in texts:
        writer.append(
            pymupdf.Point(placed.x, placed.baseline), placed.text, font=font, fontsize=placed.size
        )
    writer.write_text(page)


def pages_pdf(pages: Sequence[PageDraft]) -> bytes:
    """A text PDF of A4 pages: rules first, then the texts, each with the embedded font."""
    doc = pymupdf.open()
    for draft in pages:
        page = doc.new_page(width=PAGE_RECT.width, height=PAGE_RECT.height)
        for rule in draft.rules:
            _draw_rule(page, rule)
        _write_texts(page, draft.texts)
    return save_pdf(doc)
