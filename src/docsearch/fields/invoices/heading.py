"""The heading of an invoice (M15-T13): form, serial, number and issue date, above the item table.

The form and the serial are read after their labels; a serial written with its form digit
(``1C26TAA``) gives the form too. The serial must have the shape of a serial, the number 1 to 8
digits as written. The issue date is a date line above the table that names no other date
(signing, delivery, due). The year of the serial (``C26``, ``19`` in ``AB/19E``) must equal the
issue year to confirm both. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.domain.document_fields import FieldValue, ReadField
from docsearch.fields.finders.dates import MAX_YEAR, MIN_YEAR
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import (
    InvoiceContext,
    PageLayout,
    Reading,
    fold_words,
    with_agreement,
)
from docsearch.fields.invoices.judging import read_field
from docsearch.fields.invoices.lines import is_title_text, names_any, names_other_paper
from docsearch.fields.layout import LayoutCell
from docsearch.fields.matching import fold
from docsearch.text.numbers import calendar_date

CENTURY: Final = 2000
_FORM_RE: Final = re.compile(r"\d{1,2}(?:[A-Za-z]{1,10}\d?/\d{3})?")
_NUMBER_RE: Final = re.compile(r"\d{1,8}")
# A serial of the new form (C26TAA), optionally with the form digit in front (1C26TAA), and of
# the old form (AB/19E).
_SERIAL_NEW_RE: Final = re.compile(r"(\d?)([A-Z]\d{2}[A-Z]{3})")
_SERIAL_OLD_RE: Final = re.compile(r"[A-Z]{1,2}/(\d{2})[A-Z]{1,2}")
_SERIAL_ANY_RE: Final = re.compile(
    r"(?<![A-Za-z0-9])(?:\d?[A-Z]\d{2}[A-Z]{3}|[A-Z]{1,2}/\d{2}[A-Z]{1,2})(?![A-Za-z0-9])"
)
# Dates of a folded line: "ngày 05 tháng 03 năm 2026" (brackets allowed) and "05/03/2026".
_WORD_DATE_RE: Final = re.compile(
    r"ngay\s*(?:\(date\))?\s*(\d{1,2})\s*thang\s*(?:\(month\))?\s*(\d{1,2})"
    r"\s*nam\s*(?:\(year\))?\s*(\d{4})(?!\d)"
)
_SLASH_DATE_RE: Final = re.compile(r"(?<!\d)(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})(?!\d)")


def has_serial(text: str) -> bool:
    """True when the page text holds an invoice serial in either form."""
    return _SERIAL_ANY_RE.search(text) is not None


@dataclass(frozen=True, slots=True)
class Serial:
    """A serial value, the form digit written in front of it (or None) and its year."""

    serial: str
    form: str | None
    year: int


def parse_serial(text: str) -> Serial | None:
    """The serial of a cell text, or None when it has no serial shape."""
    new = _SERIAL_NEW_RE.fullmatch(text)
    if new is not None:
        digit, body = new.group(1), new.group(2)
        return Serial(body, digit or None, CENTURY + int(body[1:3]))
    old = _SERIAL_OLD_RE.fullmatch(text)
    if old is not None:
        return Serial(text, None, CENTURY + int(old.group(1)))
    return None


def _as_date(match: re.Match[str]) -> date | None:
    """The date of a match whose groups are day, month and year; None when it is not a date."""
    year = int(match.group(3))
    if not MIN_YEAR <= year <= MAX_YEAR:
        return None
    return calendar_date(year, int(match.group(2)), int(match.group(1)))


def _date_in(folded: str) -> tuple[int, int, date] | None:
    """The first date of a folded line as ``(start, end, date)``, or None."""
    for pattern in (_WORD_DATE_RE, _SLASH_DATE_RE):
        for match in pattern.finditer(folded):
            value = _as_date(match)
            if value is not None:
                return match.start(), match.end(), value
    return None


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


def _issue_date(folded: str) -> tuple[int, int, date, bool] | None:
    """The first date of a cell that begins it (after nothing, a label or a place), as
    ``(start, end, date, labelled)``; None when no date stands there."""
    matches = [
        (match, pattern)
        for pattern in (_WORD_DATE_RE, _SLASH_DATE_RE)
        for match in pattern.finditer(folded)
    ]
    for match, _pattern in sorted(matches, key=lambda item: item[0].start()):
        value = _as_date(match)
        prefix = folded[: match.start()]
        if value is not None and _prefix_ok(prefix):
            labelled = _CLOSE_RE.sub("", prefix.strip()) != "" or match.group(0).startswith("ngay")
            return match.start(), match.end(), value, labelled
    return None


def _beside_other_paper(page: PageLayout, cell: LayoutCell) -> bool:
    """True when the cell to the left of ``cell`` on its line names another paper or event: the
    cell then belongs to that paper ("Hợp đồng số: 05/HĐ | Ngày: 10/01/2026")."""
    left = page.left_cell(cell)
    return left is not None and names_other_paper(left.text)


def _date_readings(page: PageLayout) -> list[Reading]:
    """One reading per cell above the table that gives an issue date, not another date."""
    readings: list[Reading] = []
    for cell in page.cells:
        if not page.in_heading(cell) or _beside_other_paper(page, cell):
            continue
        text, folded, spans = fold_words(cell.words)
        if _blocked(folded):
            continue
        found = _issue_date(folded)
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


def _cell_reading(
    page: PageLayout, name: str, got: tuple[FieldValue, str], cell: LayoutCell
) -> Reading:
    value, raw = got
    return Reading(name=name, value=value, raw=raw, page=page, words=cell.words)


def _label_readings(
    page: PageLayout,
    wanted: tuple[str, ...],
    name: str,
    parse: Callable[[str], tuple[FieldValue, str] | None],
    *,
    beside_paper_blocks: bool = False,
) -> list[Reading]:
    """Readings of ``name`` from the values of the labels in ``wanted`` above the table. With
    ``beside_paper_blocks``, a label whose left neighbour names another paper gives none."""
    readings: list[Reading] = []
    for item in page.occurrences(wanted):
        if item.value is None or not page.in_heading(item.value.cell):
            continue
        if beside_paper_blocks and _beside_other_paper(page, item.cell):
            continue
        got = parse(item.value.cell.text)
        if got is not None:
            readings.append(_cell_reading(page, name, got, item.value.cell))
    return readings


def _parse_form(text: str) -> tuple[FieldValue, str] | None:
    return (text, text) if _FORM_RE.fullmatch(text) else None


def _parse_number(text: str) -> tuple[FieldValue, str] | None:
    return (text, text) if _NUMBER_RE.fullmatch(text) else None


def _parse_serial(text: str) -> tuple[FieldValue, str] | None:
    serial = parse_serial(text)
    return None if serial is None else (serial.serial, serial.serial)


def _joined_form_readings(page: PageLayout) -> list[Reading]:
    """The form digit of a serial written with it (``1C26TAA``), read after the serial label."""
    readings: list[Reading] = []
    for item in page.occurrences((*lab.SERIAL_LABELS, *lab.ENGLISH_SERIAL_LABELS)):
        if item.value is None or not page.in_heading(item.value.cell):
            continue
        serial = parse_serial(item.value.cell.text)
        if serial is not None and serial.form is not None:
            digit = (serial.form, serial.form)
            readings.append(_cell_reading(page, names.INVOICE_FORM, digit, item.value.cell))
    return readings


def _confirmed(serials: list[Reading], dates: list[Reading]) -> tuple[list[Reading], list[Reading]]:
    """The first serial and the first date, each confirmed by the other's year when both exist."""
    if not serials or not dates:
        return serials, dates
    serial = parse_serial(str(serials[0].value))
    issue = dates[0].value
    if serial is None or not isinstance(issue, date):
        return serials, dates
    agreed = serial.year == issue.year
    return (
        [with_agreement(serials[0], agreed), *serials[1:]],
        [with_agreement(dates[0], agreed), *dates[1:]],
    )


def read_heading(ctx: InvoiceContext, limit: float) -> list[ReadField]:
    """Form, serial, number and issue date of the invoice (page 1 only), in that order."""
    page = ctx.first()
    if page is None:
        return []
    serials = _label_readings(
        page, (*lab.SERIAL_LABELS, *lab.ENGLISH_SERIAL_LABELS), names.INVOICE_SERIAL, _parse_serial
    )
    dates = _date_readings(page)
    serials, dates = _confirmed(serials, dates)
    forms = _label_readings(page, lab.FORM_LABELS, names.INVOICE_FORM, _parse_form)
    forms += _joined_form_readings(page)
    numbers = _label_readings(
        page,
        (*lab.NUMBER_LABELS, *lab.ENGLISH_NUMBER_LABELS),
        names.INVOICE_NUMBER,
        _parse_number,
        beside_paper_blocks=True,
    )
    groups = (
        (names.INVOICE_FORM, forms),
        (names.INVOICE_SERIAL, serials),
        (names.INVOICE_NUMBER, numbers),
        (names.ISSUE_DATE, dates),
    )
    found = [read_field(name, readings, ctx.source, limit) for name, readings in groups]
    return [item for item in found if item is not None]
