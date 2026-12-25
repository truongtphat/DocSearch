"""The amount in words of an invoice (M15-T13): "Số tiền viết bằng chữ: …", wrapped onto up to
three lines below, without its closing full stop.

A wrapped line is a cell below the value that starts small (a lower-case letter) and is made of
words only, aligned with the value or its label (``wrap.continuation``). The wording ends at the
first line that ends with a full stop. A scan's wording is never sure: OCR drops the diacritics of
Vietnamese with high confidence, so it carries the doubt ``scan_wording``. Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.domain.document_fields import RecordSource
from docsearch.domain.preview import WordBox
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import PageLayout, Reading
from docsearch.fields.invoices.lines import NAME_EDGE
from docsearch.fields.invoices.wrap import continuation
from docsearch.fields.layout import LayoutCell
from docsearch.fields.layout_labels import LabelOnPage
from docsearch.fields.matching import contains_words, fold
from docsearch.text.languages.vi.number_words import parse_vietnamese_number

SCAN_WORDING: Final = "scan_wording"
WRAP_LINES: Final = 3


@dataclass(frozen=True, slots=True)
class Words:
    """The amount in words: its reading, its number when the words read as one, its currency."""

    reading: Reading
    number: int | None
    code: str | None


# Marks in front of the words that are no letter or digit ("_ mười lăm triệu"): not part of them.
_LEADING_MARKS: Final = re.compile(r"^[\W_]+")


def _clean_start(text: str) -> str:
    """The text without the leading marks and blanks."""
    return _LEADING_MARKS.sub("", text.strip())


def _wording_line(cell: LayoutCell) -> bool:
    """A cell that goes on a wording: it starts small and holds words only."""
    text = _clean_start(cell.text)
    return text[:1].islower() and text.rstrip(".").replace(" ", "").isalpha()


def _wording_cells(page: PageLayout, label: LabelOnPage, cell: LayoutCell) -> list[LayoutCell]:
    """The cells that continue the wording below its value, up to the first full stop."""
    if cell.text.rstrip().endswith("."):
        return []
    below = continuation(page, cell, (cell.x0, label.cell.x0), _wording_line, max_lines=WRAP_LINES)
    out: list[LayoutCell] = []
    for item in below:
        out.append(item)
        if item.text.rstrip().endswith("."):
            break
    return out


def _words_text(page: PageLayout, label: LabelOnPage) -> tuple[str, tuple[WordBox, ...]] | None:
    """The text and the word boxes of the amount in words after one label, wrapped if needed."""
    if label.value is None:
        return None
    cell = label.value.cell
    cells = [cell, *_wording_cells(page, label, cell)]
    text = " ".join(_clean_start(item.text).rstrip(".") for item in cells).strip(NAME_EDGE)
    words = tuple(word for item in cells for word in item.words)
    return (text, words) if text else None


def _words_currency(text: str) -> str | None:
    folded = fold(text)
    if contains_words(folded, "dong") or contains_words(folded, "vnd"):
        return "VND"
    if contains_words(folded, "do la") or contains_words(folded, "usd"):
        return "USD"
    return None


def words_readings(pages: Sequence[PageLayout], source: RecordSource) -> list[Words]:
    """The amount in words of each page read; a scan's wording carries ``scan_wording``."""
    doubts = (SCAN_WORDING,) if source is RecordSource.SCAN else ()
    found: list[Words] = []
    for page in pages:
        for item in page.occurrences(lab.WORDS_LABELS):
            got = _words_text(page, item)
            if got is None:
                continue
            value, words = got
            reading = Reading(
                name=names.AMOUNT_IN_WORDS,
                value=value,
                raw=value,
                page=page,
                words=words,
                doubts=doubts,
            )
            found.append(Words(reading, parse_vietnamese_number(value), _words_currency(value)))
    return found


def main_words(words: Sequence[Words]) -> Words | None:
    """The first amount in words in reading order, or None."""
    return min(words, key=lambda item: item.reading.top_left, default=None)
