"""Placement helpers of the synthetic invoice layouts (M15-T19).

Each helper puts texts on a ``PageBuilder`` and returns the next free height, so a layout is a
sequence of calls. Nothing here decides the arrangement; the layout modules do. Labels and
values are one text when the label is left of the value (the passage is then a part of the
text), and two texts when the label is above it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceLine
from docsearch_testkit.invoice_content import Style, drawn, money
from docsearch_testkit.invoice_page import BODY_PT, FieldPiece, PageBuilder, text_width
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

TABLE_PT: Final = 9.0
ROW_PT: Final = 14.0
STACK_PT: Final = 14.0
RIGHT_EDGE: Final = float(PAGE_RECT.width - MARGIN)
NUMBER_GAP: Final = 12.0
NUMERIC_CELLS: Final = (3, 4, 5)


@dataclass(frozen=True, slots=True)
class Columns:
    """Left edges of the item table columns (STT, name, unit, quantity, price, amount).

    ``unit`` is None when the table has no unit column.
    """

    no: float
    name: float
    unit: float | None
    qty: float
    price: float
    amount: float


DEFAULT_COLUMNS: Final = Columns(no=60, name=84, unit=290, qty=330, price=380, amount=470)
NO_UNIT_COLUMNS: Final = Columns(no=60, name=84, unit=None, qty=290, price=350, amount=440)


@dataclass(frozen=True, slots=True)
class Amounts:
    """The written amounts of an invoice: each value and its text, in the layout's style."""

    subtotal: str
    vat: str
    total: str


def amount_text(value: Decimal, style: Style, marker: str = "") -> str:
    """An amount with its currency marker (``đ``, ``VNĐ``, ``VND``, ``USD``, or none)."""
    body = money(value, style)
    return f"{body} {marker}" if marker else body


def amounts_of(inv: EInvoice, style: Style, marker: str = "") -> Amounts:
    """The three totals of ``inv`` as written in ``style``."""
    return Amounts(
        subtotal=amount_text(drawn(inv.subtotal, "subtotal"), style, marker),
        vat=amount_text(drawn(inv.vat_total, "VAT total"), style, marker),
        total=amount_text(inv.total, style, marker),
    )


def right_text(
    page: PageBuilder,
    right: float,
    baseline: float,
    text: str,
    *fields: FieldPiece,
    size: float = BODY_PT,
) -> None:
    """Place ``text`` so that it ends at ``right``."""
    page.text(right - text_width(text, size), baseline, text, *fields, size=size)


def inline(
    page: PageBuilder,
    x: float,
    baseline: float,
    label: str,
    value: FieldPiece,
    *,
    size: float = BODY_PT,
    sep: str = " ",
) -> None:
    """A label and its value in one line: ``label + sep + value.raw``."""
    page.text(x, baseline, f"{label}{sep}{value.raw}", value, size=size)


def stacked(
    page: PageBuilder,
    x: float,
    top: float,
    label: str,
    value: FieldPiece,
    *,
    size: float = BODY_PT,
) -> float:
    """A label line with the value on the line below; returns the next free baseline."""
    page.text(x, top, label, size=size)
    page.text(x, top + STACK_PT, value.raw, value, size=size)
    return top + 2 * STACK_PT


def _present(cols: Columns) -> list[tuple[int, float]]:
    """(cell index, left edge) of every column the table has, in order."""
    spots = (cols.no, cols.name, cols.unit, cols.qty, cols.price, cols.amount)
    return [(index, x) for index, x in enumerate(spots) if x is not None]


def _right_edge(cols: Columns, index: int) -> float:
    """Where the numbers of cell ``index`` end when they are right-aligned."""
    if index == NUMERIC_CELLS[0]:
        return cols.price - NUMBER_GAP
    if index == NUMERIC_CELLS[1]:
        return cols.amount - NUMBER_GAP
    return RIGHT_EDGE


def _place_texts(
    page: PageBuilder,
    cols: Columns,
    texts: Sequence[str],
    baseline: float,
    *,
    right: bool,
) -> None:
    """One text per present column (``texts`` in column order); numbers end at their edge."""
    for (index, x), text in zip(_present(cols), texts, strict=True):
        if not text:
            continue
        if right and index in NUMERIC_CELLS:
            left = _right_edge(cols, index) - text_width(text, TABLE_PT)
            page.text(left, baseline, text, size=TABLE_PT)
        else:
            page.text(x, baseline, text, size=TABLE_PT)


def table_header(
    page: PageBuilder,
    top: float,
    cols: Columns,
    headers: Sequence[str],
    *,
    right: bool = False,
) -> float:
    """Column headings on one line, one per column the table has; returns the next baseline."""
    _place_texts(page, cols, headers, top, right=right)
    return top + ROW_PT


def _qty_text(qty: Decimal | None, style: Style) -> str:
    if qty is None:
        return ""
    return f"{qty:,.3f}" if style is Style.FOREIGN else str(int(qty))


def _row_texts(index: int, item: InvoiceLine, style: Style) -> tuple[str, ...]:
    price = "" if item.unit_price is None else money(item.unit_price, style)
    amount = "" if item.amount is None else money(item.amount, style)
    number = str(item.number if item.number is not None else index)
    return (number, item.name, item.unit or "", _qty_text(item.quantity, style), price, amount)


def item_rows(
    page: PageBuilder,
    top: float,
    lines: Sequence[InvoiceLine],
    style: Style,
    cols: Columns = DEFAULT_COLUMNS,
    *,
    right: bool = False,
) -> float:
    """One line per item; returns the baseline below the last row."""
    baseline = top
    for index, item in enumerate(lines, start=1):
        cells = _row_texts(index, item, style)
        texts = [cells[cell] for cell, _ in _present(cols)]
        _place_texts(page, cols, texts, baseline, right=right)
        baseline += ROW_PT
    return baseline
