"""The context of an invoice (M15-T13): its pages with word boxes, the cells and labels of each.

``build_context`` lays out each page that has word boxes once: lines, cells (the words of a line
that stand together), the table top and every label of the invoice with the value it introduces
(``labels_on_page``). The field groups read this context and never lay a page out again. A reading
is one value read from one cell or line; its level is judged in ``judging``. Pure, no I/O. Never
log the text passed in.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain.document_fields import FieldValue, RecordSource
from docsearch.domain.preview import WordBox
from docsearch.fields.base import DocumentText, PageText, PageWords
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.lines import (
    is_table_heading,
    is_title_text,
    names_other_paper,
    strip_ordinal,
)
from docsearch.fields.layout import LayoutCell, LayoutLine, group_lines, split_cells
from docsearch.fields.layout_labels import LabelOnPage, labels_on_page
from docsearch.fields.matching import fold, phrase_hits, starts_with_words
from docsearch.text.normalize import to_nfc

# A name, number, serial or form read from a scan is sure when every one of its words has at least
# this OCR confidence (0-100). Chosen on the tuning scans: the sure precision is flat from 50 to 85.
OCR_CONFIDENCE_LIMIT: Final = 70.0
# Every label of the invoice reader, in one search per page. A blocker is in it too, so that a
# short label inside a longer one does not match.
ALL_LABELS: Final[tuple[str, ...]] = (
    *lab.ANYWHERE_LABELS,
    *lab.NUMBER_BLOCKERS,
    *lab.SELLER_BLOCKERS,
    *lab.BUYER_BLOCKERS,
    *lab.PERSON_LABELS,
    *lab.BUYER_BLOCK_LABELS,
)


@dataclass(frozen=True, slots=True)
class PageLayout:
    """One page laid out from its word boxes.

    Attributes:
        number: 1-based page number.
        text: The page text (NFC), for the spans of the readings.
        width_pt, height_pt: The page size in points.
        lines: The lines of the page, top to bottom.
        cells: The cells of every line, top to bottom and left to right (computed once).
        labels: Every label of ``ALL_LABELS`` found on the page, with its value.
        table_top: Top of the item table's heading line, or None when the page has none.
    """

    number: int
    text: str
    width_pt: float
    height_pt: float
    lines: tuple[LayoutLine, ...]
    cells: tuple[LayoutCell, ...]
    labels: tuple[LabelOnPage, ...]
    table_top: float | None

    def occurrences(self, wanted: Sequence[str]) -> tuple[LabelOnPage, ...]:
        """The labels on the page that are one of ``wanted`` and begin their cell, in page order.

        A numbered cell ("1. Đơn vị bán hàng") begins with its label after the number. A label
        inside a cell ("Địa chỉ: Số 88") is no label: the words before it are another field's.
        """
        keep = frozenset(wanted)
        return tuple(item for item in self.labels if item.label in keep and _begins(item))

    def left_cell(self, cell: LayoutCell) -> LayoutCell | None:
        """The nearest cell to the left of ``cell`` on its line, or None."""
        unit = max(cell.y1 - cell.y0, 1.0)
        left = [
            other
            for other in self.cells
            if abs(other.y0 - cell.y0) < unit / 2 and other.x1 <= cell.x0
        ]
        return max(left, key=lambda other: other.x1, default=None)

    def in_heading(self, cell: LayoutCell) -> bool:
        """True when the cell lies above the item table (every cell when there is no table)."""
        return self.table_top is None or cell.y1 <= self.table_top

    def beside_other_paper(self, cell: LayoutCell) -> bool:
        """True when the cell to the left of ``cell`` on its line names another paper or event: the
        cell then belongs to that paper ("Hợp đồng số: 05/HĐ | Ngày: 10/01/2026")."""
        left = self.left_cell(cell)
        return left is not None and names_other_paper(left.text)

    def right_cells(self, cell: LayoutCell) -> list[LayoutCell]:
        """The cells to the right of ``cell`` on its line, left to right."""
        unit = max(cell.y1 - cell.y0, 1.0)
        right = [
            other
            for other in self.cells
            if abs(other.y0 - cell.y0) < unit / 2 and other.x0 >= cell.x1
        ]
        return sorted(right, key=lambda other: other.x0)


def _begins(item: LabelOnPage) -> bool:
    """True when the label begins its cell, or directly follows the title text in it (the title and
    the sign of an invoice share a cell after OCR: "HÓA ĐƠN GIÁ TRỊ GIA TĂNG Ký hiệu: 1C26TAA")."""
    text = strip_ordinal(item.cell.text)
    if starts_with_words(text, item.label):
        return True
    hit = next((h for h in phrase_hits(text, (item.label,)) if h[1] > 0), None)
    return hit is not None and is_title_text(text[: hit[1]])


@dataclass(frozen=True, slots=True)
class InvoiceContext:
    """The laid-out pages of an invoice that have word boxes, in page order."""

    source: RecordSource
    pages: tuple[PageLayout, ...]

    def first(self) -> PageLayout | None:
        """The first page when it is page 1 and has word boxes; otherwise None."""
        if self.pages and self.pages[0].number == 1:
            return self.pages[0]
        return None


@dataclass(frozen=True, slots=True)
class Reading:
    """A value read from one cell (or line) of one page, before its level is judged.

    Attributes:
        name: The field name.
        value: The typed value.
        raw: The passage as written on the page (its words joined with single spaces).
        page: The page the words are on.
        words: The word boxes of the passage.
        labelled: True when the value stands after a label or in a known position.
        agrees: True when an independent second reading agrees, False when one disagrees,
            None when nothing confirms or refutes it.
        doubts: Doubt codes of the reader (for example ``digit_repaired``).
    """

    name: str
    value: FieldValue
    raw: str
    page: PageLayout
    words: tuple[WordBox, ...]
    labelled: bool = True
    agrees: bool | None = None
    doubts: tuple[str, ...] = ()

    @property
    def top_left(self) -> tuple[int, float, float]:
        """Reading order: page, then top, then left."""
        return (
            self.page.number,
            min(word.y0 for word in self.words),
            min(word.x0 for word in self.words),
        )


ENGLISH_LABELS: Final[tuple[str, ...]] = (
    *lab.ENGLISH_SERIAL_LABELS,
    *lab.ENGLISH_NUMBER_LABELS,
    *lab.ASCII_LABELS,
)


def _labels(words: Sequence[WordBox], *, exact: bool) -> tuple[LabelOnPage, ...]:
    """The labels of the page. The English forms count only where they begin their cell, and are
    searched apart, so that "(Serial No.)" inside a Vietnamese label's cell cuts nothing. With
    ``exact`` (a text layer) a label must be spelt as printed."""
    english = tuple(
        item
        for item in labels_on_page(words, ENGLISH_LABELS, exact=exact)
        if starts_with_words(strip_ordinal(item.cell.text), item.label)
    )
    return labels_on_page(words, ALL_LABELS, exact=exact) + english


def _layout(text: PageText, words: PageWords, source: RecordSource) -> PageLayout:
    lines = group_lines(words.words)
    cells = tuple(cell for line in lines for cell in split_cells(line))
    return PageLayout(
        number=words.number,
        text=text.text,
        width_pt=words.width_pt,
        height_pt=words.height_pt,
        lines=lines,
        cells=cells,
        labels=_labels(words.words, exact=source is RecordSource.TEXT),
        table_top=_table_top(lines),
    )


def _table_top(lines: Sequence[LayoutLine]) -> float | None:
    for line in lines:
        if is_table_heading(line_text(line)):
            return min(word.y0 for word in line.words)
    return None


def build_context(doc: DocumentText) -> InvoiceContext:
    """The layout of every page of ``doc`` that has word boxes."""
    texts = {page.number: page for page in doc.pages}
    return InvoiceContext(
        source=doc.source,
        pages=tuple(_layout(texts[item.number], item, doc.source) for item in doc.words),
    )


def fold_words(words: Sequence[WordBox]) -> tuple[str, str, tuple[tuple[WordBox, int, int], ...]]:
    """The text of some words (joined with single spaces, NFC), its folded form of the same length,
    and each word with its offsets ``(start, end)`` in that text."""
    parts: list[str] = []
    spans: list[tuple[WordBox, int, int]] = []
    pos = 0
    for word in words:
        if parts:
            parts.append(" ")
            pos += 1
        text = to_nfc(word.text)
        spans.append((word, pos, pos + len(text)))
        parts.append(text)
        pos += len(text)
    text = "".join(parts)
    return text, fold(text), tuple(spans)


def fold_line(line: LayoutLine) -> tuple[str, str, tuple[tuple[WordBox, int, int], ...]]:
    """``fold_words`` of the words of a line."""
    return fold_words(line.words)


def line_text(line: LayoutLine) -> str:
    """The words of a line joined with single spaces, in NFC."""
    return fold_line(line)[0]


def cell_raw(words: Sequence[WordBox]) -> str:
    """The passage of some words: their text joined with single spaces, in NFC."""
    return " ".join(to_nfc(word.text) for word in words)


def with_agreement(reading: Reading, agrees: bool | None) -> Reading:
    """The reading with its agreement set."""
    return dataclasses.replace(reading, agrees=agrees)
