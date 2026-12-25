"""Dates of the invoice heading (M15-T30 split of heading.py): the issue date.

An issue date is a date line above the item table that names no other date (signing,
delivery, due, contract, another paper), and that stands after nothing, a date label or a
place. A word date needs "ngày" in front of it, unless a date label stands before it (beside
it or after its colon). Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.fields.finders.dates import MAX_YEAR, MIN_YEAR
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import PageLayout, Reading, fold_words
from docsearch.fields.invoices.lines import is_title_text, names_any, names_other_paper
from docsearch.fields.matching import fold
from docsearch.text.numbers import calendar_date

_WORD_DATE_RE: Final = re.compile(
    r"ngay\s*(?:\(date\))?\s*(\d{1,2})\s*thang\s*(?:\(month\))?\s*(\d{1,2})"
    r"\s*nam\s*(?:\(year\))?\s*(\d{4})(?!\d)"
)
_SLASH_DATE_RE: Final = re.compile(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?!\d)")
# A word date without "ngày": "10 tháng 08 năm 2026" (it counts only after a date label).
_BARE_WORD_DATE_RE: Final = re.compile(
    r"(?<!\d)(\d{1,2})\s*thang\s*(\d{1,2})\s*nam\s*(\d{4})(?!\d)"
)


def _as_date(match: re.Match[str]) -> date | None:
    """The date of a match whose groups are day, month and year; None when it is not a date."""
    year = int(match.group(3))
    if not MIN_YEAR <= year <= MAX_YEAR:
        return None
    return calendar_date(year, int(match.group(2)), int(match.group(1)))


_BRACKET_RE: Final = re.compile(r"\([^)]*\)")
_PLACE_RE: Final = re.compile(r"[^,]{1,40},\s*(?:ngay)?")
_CLOSE_RE: Final = re.compile(r"[\s:.\-]+$")
_DATE_LABELS_FOLDED: Final[frozenset[str]] = frozenset(fold(item) for item in lab.DATE_LABELS)


def _blocked(folded: str) -> bool:
    """True when the cell names another paper, event or date (a contract, a signing, a delivery)."""
    return names_any(folded, lab.NOT_DATE_PHRASES) or names_other_paper(folded)


def _after_title(text: str) -> bool:
    """True when the words before a date are the title text, with or without its date label
    ("HÓA ĐƠN GIÁ TRỊ GIA TĂNG Ngày: 05/03/2026")."""
    if is_title_text(text):
        return True
    return any(
        text.endswith(" " + label) and is_title_text(text[: -len(label) - 1])
        for label in _DATE_LABELS_FOLDED
    )


def _prefix_ok(prefix: str) -> bool:
    """True when the words before a date are nothing, a date label or a place ("Hà Nội, ngày")."""
    text = _CLOSE_RE.sub("", _BRACKET_RE.sub("", prefix).strip())
    if text == "" or text in _DATE_LABELS_FOLDED or _after_title(text):
        return True
    return _PLACE_RE.fullmatch(_BRACKET_RE.sub("", prefix).strip()) is not None


def _bare_ok(prefix: str, beside_label: bool) -> bool:
    """True when a word date without "ngày" stands after a date label (in its cell, after its
    colon) or, with nothing before it in its cell, beside a date label on its left."""
    text = _CLOSE_RE.sub("", _BRACKET_RE.sub("", prefix).strip())
    return text in _DATE_LABELS_FOLDED or (text == "" and beside_label)


def _issue_date(folded: str, beside_label: bool) -> tuple[int, int, date, bool] | None:
    """The first date of a cell that begins it (after nothing, a label or a place), as
    ``(start, end, date, labelled)``; None when no date stands there. A word date without "ngày"
    counts only after a date label (see ``_bare_ok``)."""
    matches = [
        (match, pattern)
        for pattern in (_WORD_DATE_RE, _SLASH_DATE_RE, _BARE_WORD_DATE_RE)
        for match in pattern.finditer(folded)
    ]
    for match, pattern in sorted(matches, key=lambda item: item[0].start()):
        value = _as_date(match)
        prefix = folded[: match.start()]
        if value is None:
            continue
        if pattern is _BARE_WORD_DATE_RE:
            if _bare_ok(prefix, beside_label):
                return match.start(), match.end(), value, True
            continue
        if _prefix_ok(prefix):
            labelled = _CLOSE_RE.sub("", prefix.strip()) != "" or match.group(0).startswith("ngay")
            return match.start(), match.end(), value, labelled
    return None


def _is_date_label(text: str) -> bool:
    """True when the whole text is a date label ("Ngày lập", "Ngày:"), folded."""
    return _CLOSE_RE.sub("", fold(text).strip()) in _DATE_LABELS_FOLDED


def date_readings(page: PageLayout) -> list[Reading]:
    """One reading per cell above the table that gives an issue date, not another date."""
    readings: list[Reading] = []
    for cell in page.cells:
        if not page.in_heading(cell) or page.beside_other_paper(cell):
            continue
        text, folded, spans = fold_words(cell.words)
        if _blocked(folded):
            continue
        left = page.left_cell(cell)
        beside = left is not None and _is_date_label(left.text)
        found = _issue_date(folded, beside)
        if found is None:
            continue
        start, end, value, labelled = found
        readings.append(
            Reading(
                name=names.ISSUE_DATE,
                value=value,
                raw=text[start:end],
                page=page,
                words=tuple(word for word, low, high in spans if low < end and start < high),
                labelled=labelled,
            )
        )
    return readings
