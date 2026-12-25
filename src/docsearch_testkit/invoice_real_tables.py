"""Table helpers of the realistic tuning invoices (M15-T32, fix round 1).

The item table with its heading rows and its rules (a full grid, lines only, or none), the totals
with labels at a column or right-aligned against one, and the summary by VAT rate with a total
column. Values come from the drawn invoice; nothing here decides a sum. Content is never logged.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceLine
from docsearch_testkit.field_truth import SUBTOTAL, VAT_TOTAL
from docsearch_testkit.invoice_content import Style, drawn
from docsearch_testkit.invoice_page import FieldPiece, PageBuilder
from docsearch_testkit.invoice_parts import ROW_PT, right_text
from docsearch_testkit.invoice_real_parts import (
    LEFT,
    RIGHT,
    SMALL_PT,
    Grid,
    grid_head,
    item_rows,
    money_piece,
    rate_lines,
    total_money,
)

TOP_RULE: Final = 12.0
RULE_BELOW: Final = 4.0
EDGE_GAP: Final = 4.0
LABEL_END_GAP: Final = 10.0


@dataclass(frozen=True, slots=True)
class TableBox:
    """Where the rules of an item table run: its outer edges, the lines of its heading and of its
    last item, and whether the columns have lines too (a full grid)."""

    left: float
    right: float
    top: float
    head_bottom: float
    bottom: float
    full: bool


def item_table(  # noqa: PLR0917 - a table needs its page, top, grid, heads, lines and style
    page: PageBuilder,
    top: float,
    grid: Grid,
    heads: Sequence[dict[str, str]],
    lines: Sequence[InvoiceLine],
    style: Style,
    *,
    rules: str,
    seconds: Mapping[int, str] | None = None,
    left: float = LEFT,
    right: float = RIGHT,
) -> float:
    """The heading rows (and any column numbers), the items, then the rules: ``rules`` is
    ``full`` (a grid), ``horizontal`` (lines only above, under and below) or ``none``.
    Returns the next baseline after the items."""
    if rules == "full":
        grid = _inset(grid, right)
    cursor = top
    for head in heads:
        cursor = grid_head(page, cursor, grid, head)
    last_head = cursor - ROW_PT
    end = item_rows(page, cursor, grid, lines, style, seconds=seconds)
    if rules != "none":
        box = TableBox(
            left=left,
            right=right,
            top=top - TOP_RULE,
            head_bottom=last_head + RULE_BELOW,
            bottom=end - ROW_PT + RULE_BELOW,
            full=rules == "full",
        )
        table_rules(page, grid, box)
    return end


def _inset(grid: Grid, right: float) -> Grid:
    """The columns of a full grid, moved in from the lines at the edges of the table."""
    return {
        name: (x - EDGE_GAP if x == right else x, True) if to_right else (x + EDGE_GAP, False)
        for name, (x, to_right) in grid.items()
    }


def _edges(grid: Grid, left: float, right: float) -> list[float]:
    """The x of every column line: just left of a left-aligned column, else just right of a
    numeric one. Two neighbours share one line, and no line touches a text."""
    columns = sorted(grid.values())
    edges = {left, right}
    for index, (x, to_right) in enumerate(columns):
        next_starts_left = index + 1 < len(columns) and not columns[index + 1][1]
        if to_right and next_starts_left:
            continue
        edge = x + EDGE_GAP if to_right else x - EDGE_GAP
        if left < edge < right:
            edges.add(edge)
    return sorted(edges)


def table_rules(page: PageBuilder, grid: Grid, box: TableBox) -> None:
    """Lines of an item table: above the heading, under it and under the last item; with
    ``full`` also a line on every column edge."""
    for y in (box.top, box.head_bottom, box.bottom):
        page.rule(box.left, y, box.right)
    if box.full:
        for x in _edges(grid, box.left, box.right):
            page.vertical(x, box.top, box.bottom)


def total_rows(
    page: PageBuilder,
    top: float,
    label_x: float,
    right: float,
    rows: Sequence[tuple[str, tuple[str, *tuple[FieldPiece, ...]]]],
) -> float:
    """Labels at ``label_x``, their amounts ending at ``right``. Returns the next baseline."""
    cursor = top
    for label, (text, *fields) in rows:
        page.text(label_x, cursor, label)
        right_text(page, right, cursor, text, *fields)
        cursor += ROW_PT
    return cursor


def right_label_rows(
    page: PageBuilder,
    top: float,
    label_end: float,
    rows: Sequence[tuple[str, tuple[str, *tuple[FieldPiece, ...]]]],
) -> float:
    """Labels right-aligned against ``label_end``, each amount to the right of its label."""
    cursor = top
    for label, (text, *fields) in rows:
        right_text(page, label_end, cursor, label)
        page.text(label_end + LABEL_END_GAP, cursor, text, *fields)
        cursor += ROW_PT
    return cursor


def rate_total_table(
    page: PageBuilder,
    top: float,
    inv: EInvoice,
    style: Style,
    *,
    label_x: float,
    cols: tuple[float, float, float],
    headings: tuple[str, str, str, str],
    marker: str,
) -> float:
    """The summary by VAT rate with a total column: the last row carries the subtotal, the VAT
    and the payment total under their headings. Returns the next baseline."""
    rate_head, before_head, tax_head, total_head = headings
    page.text(label_x, top, "Tổng hợp", size=SMALL_PT)
    head = top + ROW_PT
    page.text(label_x, head, rate_head, size=SMALL_PT)
    for x, text in zip(cols, (before_head, tax_head, total_head), strict=True):
        right_text(page, x, head, text, size=SMALL_PT)
    cursor = rate_lines(
        page, head + ROW_PT, label_x, (cols[0], cols[1]), inv.rate_summaries, style=style
    )
    page.text(label_x, cursor, "Cộng")
    subtotal = money_piece(SUBTOTAL, drawn(inv.subtotal, "subtotal"), style)
    vat = money_piece(VAT_TOTAL, drawn(inv.vat_total, "VAT total"), style)
    total = total_money(inv.total, style, marker)
    for x, (text, *fields) in zip(cols, (subtotal, vat, total), strict=True):
        right_text(page, x, cursor, text, *fields)
    return cursor + ROW_PT
