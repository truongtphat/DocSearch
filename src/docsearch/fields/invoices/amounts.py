"""Amounts of an invoice (M15-T13): the value of a total label, the table total row, the per-rate
lines.

An amount is the value of a label (``Cộng tiền hàng``, ``Tổng tiền thuế``, ``Tổng cộng``) on any
page read: in the label's cell after it, or the cell to its right on the same line. A line whose
label or whose left neighbour names a rate ("Thuế GTGT (10%)", "Thuế suất GTGT: 10%") is a rate
line. A table total row ("Tổng cộng · 100.000 · 10.000 · 110.000") has two or more amounts to the
right of its label: it gives subtotal, VAT and total only when it has exactly three and they add up,
and nothing otherwise. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.fields.finders.amounts import read_number
from docsearch.fields.finders.base import DIGIT_REPAIRED, repair_digits
from docsearch.fields.finders.currency import currency_code
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.context import PageLayout, Reading
from docsearch.fields.invoices.lines import is_rate_text
from docsearch.fields.layout import LayoutCell
from docsearch.fields.layout_labels import LabelOnPage
from docsearch.fields.matching import fold

_MARKER_RE: Final = re.compile(r"\s*(đồng|vnđ|vnd|usd|us\$|eur|đ|₫|\$|€)\s*$", re.IGNORECASE)
# An OCR reading of the mark đ as "d" after a number; the value is right, the doubt says so.
_OCR_DONG_RE: Final = re.compile(r"(?<=\d)\s+d\s*$")
MARKER_REPAIRED: Final = "marker_repaired"


@dataclass(frozen=True, slots=True)
class Amount:
    """An amount read from a cell: its value, its currency code (or None) and the marker."""

    value: Decimal
    code: str | None
    marker: str
    doubts: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AmountReading:
    """A reading of an amount with its amount; ``rate`` is True for a per-rate line."""

    reading: Reading
    amount: Amount
    rate: bool


def amount_of(text: str) -> Amount | None:
    """The amount of a cell text such as ``11.214.000 đ`` or ``80,883.89 USD``, or None."""
    ocr_mark = _OCR_DONG_RE.search(text)
    if ocr_mark is not None:
        return _with_marker(text[: ocr_mark.start()], "đ", (MARKER_REPAIRED,))
    match = _MARKER_RE.search(text)
    if match is None:
        return _with_marker(text, "", ())
    return _with_marker(text[: match.start()], match.group(1), ())


def _with_marker(number: str, marker: str, doubts: tuple[str, ...]) -> Amount | None:
    """The amount of a number with its currency marker (the marker's code, or none)."""
    code = currency_code(marker, suffix=True, grouped=True) if marker else None
    repaired = repair_digits((number.strip(),))
    if repaired is None:
        return None
    (clean,), changed = repaired
    read = read_number(clean, "VND" if code in (None, "VND") else code)
    if read is None:
        return None
    value, more = read
    found = ((DIGIT_REPAIRED,) if changed else ()) + more + doubts
    return Amount(value, code, marker, found)


def _cell_amount(cell: LayoutCell) -> Amount | None:
    return amount_of(cell.text)


def _label_amount(page: PageLayout, item: LabelOnPage) -> tuple[LayoutCell, Amount] | None:
    """The amount of a label: its value when that is an amount, else the cell to its right (a label
    that shares its cell with a longer text, "Cộng tiền hàng hóa, dịch vụ: …")."""
    candidates: list[LayoutCell] = []
    if item.value is not None:
        candidates.append(item.value.cell)
    right = page.right_cells(item.cell)
    if right:
        candidates.append(right[0])
    for cell in candidates:
        amount = _cell_amount(cell)
        if amount is not None:
            return cell, amount
    return None


def _row_cells(page: PageLayout, item: LabelOnPage) -> list[tuple[LayoutCell, Amount]]:
    """The amounts of the cells to the right of a label on its line, left to right."""
    found: list[tuple[LayoutCell, Amount]] = []
    for cell in page.right_cells(item.cell):
        amount = _cell_amount(cell)
        if amount is not None:
            found.append((cell, amount))
    return found


def _is_rate(page: PageLayout, item: LabelOnPage) -> bool:
    """True when the label's cell names a rate, or a cell to its left on the line does."""
    if is_rate_text(item.cell.text):
        return True
    unit = max(item.cell.y1 - item.cell.y0, 1.0)
    return any(
        is_rate_text(other.text)
        for other in page.cells
        if abs(other.y0 - item.cell.y0) < unit / 2 and other.x1 <= item.cell.x0
    )


def _reading(
    page: PageLayout, name: str, cell: LayoutCell, amount: Amount, *, labelled: bool
) -> Reading:
    return Reading(
        name=name,
        value=amount.value,
        raw=cell.text,
        page=page,
        words=cell.words,
        labelled=labelled,
        doubts=amount.doubts,
    )


def amount_readings(
    pages: Sequence[PageLayout], wanted: tuple[str, ...], name: str
) -> list[AmountReading]:
    """The single amounts after the labels ``wanted`` on any page read (table rows excluded)."""
    found: list[AmountReading] = []
    for page in pages:
        for item in page.occurrences(wanted):
            if len(_row_cells(page, item)) >= 2:
                continue
            got = _label_amount(page, item)
            if got is None:
                continue
            cell, amount = got
            reading = _reading(page, name, cell, amount, labelled=True)
            found.append(AmountReading(reading, amount, _is_rate(page, item)))
    return found


def _row_values(
    page: PageLayout, item: LabelOnPage
) -> tuple[LayoutCell, LayoutCell, LayoutCell, Amount, Amount, Amount] | None:
    """The three cells and amounts of a total row that adds up (subtotal, VAT, total), or None."""
    cells = _row_cells(page, item)
    if len(cells) != 3:
        return None
    (sub_cell, sub), (vat_cell, vat), (total_cell, total) = cells
    if sub.value + vat.value != total.value:
        return None
    return sub_cell, vat_cell, total_cell, sub, vat, total


_SALES_PREFIX: Final = re.compile(
    re.escape(fold(lab.SALES_TOTAL_LABEL)).replace(",", ",?") + r"\s*[:.]?\s*"
)


def sales_readings(pages: Sequence[PageLayout]) -> list[AmountReading]:
    """The amounts after the sales total label ("Cộng tiền bán hàng hóa, dịch vụ: 100.000") on any
    page read. The comma is optional; the label stands at the start of its cell."""
    found: list[AmountReading] = []
    for page in pages:
        for cell in page.cells:
            match = _SALES_PREFIX.match(fold(cell.text))
            if match is None:
                continue
            amount = amount_of(cell.text[match.end() :])
            if amount is not None:
                reading = _reading(page, names.TOTAL, cell, amount, labelled=True)
                found.append(AmountReading(reading, amount, rate=False))
    return found


def row_readings(pages: Sequence[PageLayout]) -> dict[str, list[AmountReading]]:
    """Subtotal, VAT and total from the total rows of any page read (see the module text)."""
    found: dict[str, list[AmountReading]] = {
        names.SUBTOTAL: [],
        names.VAT_TOTAL: [],
        names.TOTAL: [],
    }
    for page in pages:
        for item in page.occurrences(lab.TOTAL_LABELS):
            values = _row_values(page, item)
            if values is None:
                continue
            sub_cell, vat_cell, total_cell, sub, vat, total = values
            for field, cell, amount in (
                (names.SUBTOTAL, sub_cell, sub),
                (names.VAT_TOTAL, vat_cell, vat),
                (names.TOTAL, total_cell, total),
            ):
                reading = _reading(page, field, cell, amount, labelled=True)
                found[field].append(AmountReading(reading, amount, rate=False))
    return found
