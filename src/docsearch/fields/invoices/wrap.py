"""Continuation lines (M15-T13): a name or an amount in words that wraps onto the lines below.

A continuation is the nearest cell below the last line of the value, within a line and a half, that
starts at the left edge of the value or of its label (within two word heights), holds no label and
no colon. Each reader says which cells it accepts. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Final

from docsearch.fields.invoices.context import PageLayout
from docsearch.fields.layout import LayoutCell

GAP_LINES: Final = 1.5
ALIGN_UNITS: Final = 2.0


def _unit(cell: LayoutCell) -> float:
    return max(cell.y1 - cell.y0, 1.0)


def _aligned(cell: LayoutCell, xs: Sequence[float], unit: float) -> bool:
    return min(abs(cell.x0 - x) for x in xs) <= ALIGN_UNITS * unit


def _is_label_cell(page: PageLayout, cell: LayoutCell) -> bool:
    return any(item.cell == cell for item in page.labels)


def _next_below(
    page: PageLayout,
    last: LayoutCell,
    xs: Sequence[float],
    accept: Callable[[LayoutCell], bool],
) -> LayoutCell | None:
    unit = _unit(last)
    below = [
        other
        for other in page.cells
        if last.y1 <= other.y0 <= last.y1 + GAP_LINES * unit
        and _aligned(other, xs, unit)
        and ":" not in other.text
        and not _is_label_cell(page, other)
        and accept(other)
    ]
    return min(below, key=lambda other: other.y0, default=None)


def continuation(
    page: PageLayout,
    cell: LayoutCell,
    xs: Sequence[float],
    accept: Callable[[LayoutCell], bool],
    max_lines: int,
) -> list[LayoutCell]:
    """The cells that continue ``cell`` below it, one per line, at most ``max_lines``."""
    found: list[LayoutCell] = []
    last = cell
    for _ in range(max_lines):
        following = _next_below(page, last, xs, accept)
        if following is None:
            break
        found.append(following)
        last = following
    return found
