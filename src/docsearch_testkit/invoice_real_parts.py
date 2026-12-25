"""Placement helpers of the realistic tuning invoices (M15-T32).

The families of ``invoice_layouts_real*`` place their texts with these helpers: a label beside
its value, a centred or right-aligned line, an item table with a grid of cells, and the money
text of a total. Values come from the public builders (``draw_invoice``, ``money``), so sums and
words are right; nothing here decides what a page shows. Content is never logged.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceLine, RateSummary
from docsearch_testkit.field_truth import CURRENCY, ISSUE_DATE, SUBTOTAL, TOTAL, VAT_TOTAL
from docsearch_testkit.invoice_content import Style, drawn, money
from docsearch_testkit.invoice_page import BODY_PT, FieldPiece, PageBuilder, text_width
from docsearch_testkit.invoice_parts import ROW_PT, TABLE_PT, amount_text, right_text
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT

LEFT: Final = float(MARGIN)
RIGHT: Final = float(PAGE_RECT.width - MARGIN)
SMALL_PT: Final = 8.5
TITLE_PT: Final = 12.0
VALUE_GAP: Final = 110.0
GAP_BESIDE: Final = 12.0
SUMMARY_LABEL_X: Final = 300.0
SUMMARY_COLS: Final = (440.0, 520.0)
# A cell of a grid: its left edge, or its right edge when the flag is True (numbers).
Cell = tuple[float, bool]
Grid = Mapping[str, Cell]
ITEM_KEYS: Final = ("no", "name", "unit", "qty", "price", "rate", "amount")


def centred(
    page: PageBuilder, baseline: float, text: str, *fields: FieldPiece, size: float = BODY_PT
) -> None:
    """Place ``text`` centred on the page width."""
    x = (PAGE_RECT.width - text_width(text, size)) / 2
    page.text(x, baseline, text, *fields, size=size)


def ending_at_right(
    page: PageBuilder, baseline: float, text: str, *fields: FieldPiece, size: float = BODY_PT
) -> None:
    """Place ``text`` so that it ends at the right margin."""
    right_text(page, RIGHT, baseline, text, *fields, size=size)


def labelled(
    page: PageBuilder, x: float, baseline: float, label: str, value: str, *fields: FieldPiece
) -> None:
    """A label at ``x`` and its value a gap to the right, on the same baseline."""
    page.text(x, baseline, label, size=SMALL_PT)
    page.text(x + VALUE_GAP, baseline, value, *fields)


def date_padded(day: date) -> str:
    """The issue date in words with two-digit day and month: "05 tháng 03 năm 2026"."""
    return f"{day.day:02d} tháng {day.month:02d} năm {day.year}"


def bilingual_date(day: date) -> str:
    """The issue date with the English words in brackets: "05 tháng (month) 03 năm (year) 2026"."""
    return f"{day.day:02d} tháng (month) {day.month:02d} năm (year) {day.year}"


def date_piece(day: date) -> FieldPiece:
    """The issue date field, its passage the date in words without any label."""
    return FieldPiece(ISSUE_DATE, day, date_padded(day))


def money_parts(value: Decimal, style: Style, marker: str = "") -> tuple[str, str]:
    """The amount as written (with its marker) and the number alone, which is the passage."""
    return amount_text(value, style, marker), money(value, style)


def money_piece(
    name: str, value: Decimal, style: Style, marker: str = ""
) -> tuple[str, FieldPiece]:
    """An amount text and the field whose passage is its number."""
    text, body = money_parts(value, style, marker)
    return text, FieldPiece(name, value, body)


# The currency of a total's marker in the real layouts (the marker is the only currency there).
REAL_CURRENCY_OF_MARKER: Final[dict[str, str]] = {"đ": "VND", "đồng": "VND", "VND": "VND"}


def total_money(
    value: Decimal, style: Style, marker: str = ""
) -> tuple[str, *tuple[FieldPiece, ...]]:
    """The total's amount text, its field and, when a marker stands after it, the currency field
    (the same convention as the other tuning layouts)."""
    text, piece = money_piece(TOTAL, value, style, marker)
    code = REAL_CURRENCY_OF_MARKER.get(marker)
    if code is None:
        return text, piece
    return text, piece, FieldPiece(CURRENCY, code, marker)


def put(
    page: PageBuilder,
    grid: Grid,
    key: str,
    baseline: float,
    text: str,
    *fields: FieldPiece,
    size: float = TABLE_PT,
) -> None:
    """Place ``text`` in the cell ``key`` of ``grid``: left-aligned, or ending at its edge."""
    x, to_right = grid[key]
    if to_right:
        right_text(page, x, baseline, text, *fields, size=size)
    else:
        page.text(x, baseline, text, *fields, size=size)


def grid_head(page: PageBuilder, top: float, grid: Grid, labels: Mapping[str, str]) -> float:
    """One line of column headings; returns the baseline below it."""
    for key, text in labels.items():
        put(page, grid, key, top, text)
    return top + ROW_PT


def item_cells(index: int, line: InvoiceLine, style: Style) -> dict[str, str]:
    """The text of every cell of an item line, as written in ``style``."""
    cells = {"no": str(line.number if line.number is not None else index), "name": line.name}
    cells["unit"] = line.unit or ""
    if line.quantity is not None:
        cells["qty"] = str(int(line.quantity))
    if line.unit_price is not None:
        cells["price"] = money(line.unit_price, style)
    cells["rate"] = line.vat_rate or ""
    if line.amount is not None:
        cells["amount"] = money(line.amount, style)
    return cells


def item_row(
    page: PageBuilder,
    top: float,
    grid: Grid,
    index: int,
    line: InvoiceLine,
    *,
    style: Style,
    second: str | None = None,
) -> float:
    """One item line; ``second`` continues its name on the line below. Returns the next baseline."""
    cells = item_cells(index, line, style)
    for key in ITEM_KEYS:
        if key in grid and cells.get(key):
            put(page, grid, key, top, cells[key])
    if second is None:
        return top + ROW_PT
    x, _ = grid["name"]
    page.text(x, top + ROW_PT, second, size=TABLE_PT)
    return top + 2 * ROW_PT


def item_rows(
    page: PageBuilder,
    top: float,
    grid: Grid,
    lines: Sequence[InvoiceLine],
    style: Style,
    *,
    seconds: Mapping[int, str] | None = None,
) -> float:
    """Every item line in order; ``seconds`` maps an item number to its second name line."""
    cursor = top
    for index, line in enumerate(lines, start=1):
        second = None if seconds is None else seconds.get(index)
        cursor = item_row(page, cursor, grid, index, line, style=style, second=second)
    return cursor


def english_code(page: PageBuilder, top: float, code: str, piece: FieldPiece) -> None:
    """A label and its English form on two lines; the value stands beside the English form."""
    page.text(LEFT, top, "Mã số thuế", size=SMALL_PT)
    page.text(LEFT, top + ROW_PT, "(Tax code)", size=SMALL_PT)
    page.text(LEFT + VALUE_GAP, top + ROW_PT, code, piece)


def three_numbers(page: PageBuilder, top: float, inv: EInvoice, style: Style, marker: str) -> float:
    """Three headings and under each one its amount; the total carries ``marker``. Returns the
    next baseline."""
    headings = (("Tiền hàng", 380.0), ("Tiền thuế GTGT", 450.0), ("Thanh toán", RIGHT))
    for text, right in headings:
        right_text(page, right, top, text, size=SMALL_PT)
    subtotal = money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), style)
    vat = money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), style)
    total = total_money(inv.total, style, marker)
    for (_, right), (text, *fields) in zip(headings, (subtotal, vat, total), strict=True):
        right_text(page, right, top + ROW_PT, text, *fields)
    return top + 2 * ROW_PT


def total_lines(
    page: PageBuilder,
    top: float,
    label_x: float,
    rows: Sequence[tuple[str, tuple[str, *tuple[FieldPiece, ...]]]],
) -> float:
    """Labels at ``label_x``, their amounts ending at the right margin. Returns the next line."""
    cursor = top
    for label, (text, *fields) in rows:
        page.text(label_x, cursor, label)
        ending_at_right(page, cursor, text, *fields)
        cursor += ROW_PT
    return cursor


def rate_lines(
    page: PageBuilder,
    top: float,
    rate_x: float,
    cols: tuple[float, float],
    summaries: Sequence[RateSummary],
    *,
    style: Style,
) -> float:
    """One line per VAT rate: the rate, its amount before VAT and its VAT. Returns the next line."""
    cursor = top
    for summary in summaries:
        page.text(rate_x, cursor, summary.vat_rate, size=TABLE_PT)
        right_text(page, cols[0], cursor, money(summary.taxable_amount, style), size=TABLE_PT)
        if summary.vat_amount is not None:
            right_text(page, cols[1], cursor, money(summary.vat_amount, style), size=TABLE_PT)
        cursor += ROW_PT
    return cursor


def rate_table(page: PageBuilder, top: float, inv: EInvoice, style: Style) -> float:
    """The summary by VAT rate: a caption, a heading, one line per rate and a last total row
    carrying the subtotal and the VAT total as fields. Returns the next baseline."""
    page.text(SUMMARY_LABEL_X, top, "Tổng hợp", size=SMALL_PT)
    head = top + ROW_PT
    page.text(SUMMARY_LABEL_X, head, "Thuế suất", size=SMALL_PT)
    right_text(page, SUMMARY_COLS[0], head, "Thành tiền", size=SMALL_PT)
    right_text(page, SUMMARY_COLS[1], head, "Tiền thuế", size=SMALL_PT)
    cursor = rate_lines(
        page, head + ROW_PT, SUMMARY_LABEL_X, SUMMARY_COLS, inv.rate_summaries, style=style
    )
    page.text(SUMMARY_LABEL_X, cursor, "Cộng")
    subtotal = money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), style)
    vat = money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), style)
    right_text(page, SUMMARY_COLS[0], cursor, *subtotal)
    right_text(page, SUMMARY_COLS[1], cursor, *vat)
    return cursor + ROW_PT
