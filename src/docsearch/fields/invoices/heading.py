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
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import (
    InvoiceContext,
    PageLayout,
    Reading,
    with_agreement,
)
from docsearch.fields.invoices.heading_date import date_readings
from docsearch.fields.invoices.judging import read_field
from docsearch.fields.layout import LayoutCell
from docsearch.fields.matching import fold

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
        if beside_paper_blocks and page.beside_other_paper(item.cell):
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


def _joined_readings(page: PageLayout) -> tuple[list[Reading], list[Reading]]:
    """The form digit of a serial written with it (``1C26TAA``), read after a serial label; after a
    form label ("Mẫu số - Ký hiệu: 1C26TAA") the serial is read too. Returns (forms, serials)."""
    forms: list[Reading] = []
    serials: list[Reading] = []
    labels = (*lab.FORM_LABELS, *lab.SERIAL_LABELS, *lab.ENGLISH_SERIAL_LABELS)
    for item in page.occurrences(labels):
        if item.value is None or not page.in_heading(item.value.cell):
            continue
        serial = parse_serial(item.value.cell.text)
        if serial is None or serial.form is None:
            continue
        cell = item.value.cell
        forms.append(_cell_reading(page, names.INVOICE_FORM, (serial.form, serial.form), cell))
        if item.label in lab.FORM_LABELS:
            body = (serial.serial, serial.serial)
            serials.append(_cell_reading(page, names.INVOICE_SERIAL, body, cell))
    return forms, serials


_SHORT_FORM_LABEL_RE: Final = re.compile(r"mau\s*(?:\([^()]*\))?\s*:?\s*(\d{1,2})?")
_FORM_DIGITS_RE: Final = re.compile(r"\d{1,2}")


def _short_form_readings(page: PageLayout) -> list[Reading]:
    """The form of a short form label, "Mẫu: 1" in one cell or "Mẫu:" with the digit beside it. The
    label must be the whole cell: "Lô Mẫu, Giả Lập" or "Hàng mẫu: 7" is no form."""
    readings: list[Reading] = []
    for cell in page.cells:
        if not page.in_heading(cell):
            continue
        match = _SHORT_FORM_LABEL_RE.fullmatch(fold(cell.text).strip())
        if match is None:
            continue
        if match.group(1) is not None:
            digits, value = match.group(1), cell
        else:
            right = page.right_cells(cell)
            if not right or _FORM_DIGITS_RE.fullmatch(right[0].text.strip()) is None:
                continue
            digits, value = right[0].text.strip(), right[0]
        readings.append(_cell_reading(page, names.INVOICE_FORM, (digits, digits), value))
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
    joined_forms, joined_serials = _joined_readings(page)
    serials = _label_readings(
        page, (*lab.SERIAL_LABELS, *lab.ENGLISH_SERIAL_LABELS), names.INVOICE_SERIAL, _parse_serial
    )
    serials += joined_serials
    dates = date_readings(page)
    serials, dates = _confirmed(serials, dates)
    forms = _label_readings(page, lab.FORM_LABELS, names.INVOICE_FORM, _parse_form)
    forms += joined_forms + _short_form_readings(page)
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
