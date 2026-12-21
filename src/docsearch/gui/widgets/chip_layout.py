"""Page chips of a result card (M14-T10): where each chip goes in its row. Pure logic, no painting.

A chip is one matching page of the file, ``Trang 2``. The chips run from left to right while they
fit before the right edge; at most ``CHIPS_SHOWN`` of them, and the units that get no chip are
counted in a muted ``+N``. The widths come from a :class:`ChipMetrics`, so the layout is tested
with a fake width function. The painter and the click handler both use :func:`layout_chips`.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Protocol

from PySide6.QtCore import QPoint, QRect

from docsearch.domain.models import FileGroup, SearchHit

CHIPS_SHOWN = 8
CHIP_PAD_X = 6
CHIP_GAP = 6


class ChipMetrics(Protocol):
    """The texts of a card and how wide they are; the Qt implementation is in ``card_paint``."""

    def chip_text(self, unit: int) -> str:
        """The text of the chip of ``unit``, e.g. ``Trang 2``."""

    def more_text(self, count: int) -> str:
        """The text that counts the units without a chip, e.g. ``+3``."""

    def text_width(self, text: str) -> int:
        """The width of ``text`` in pixels."""


@dataclass(frozen=True, slots=True)
class ChipSpec:
    """One chip: the unit it jumps to and its rectangle in the row."""

    unit: int
    rect: QRect


@dataclass(frozen=True, slots=True)
class ChipLayout:
    """The chips that fit, how many units have none, and where the ``+N`` text starts.

    ``active_hidden`` is True when the active unit is one of the hidden units (it has no chip).
    ``more`` is the rectangle of the ``+N`` text, ``None`` when every unit has a chip.
    """

    chips: tuple[ChipSpec, ...]
    hidden: int
    active_hidden: bool
    more: QRect | None


@dataclass(frozen=True, slots=True)
class ActiveUnit:
    """The page the preview shows: its file and unit number."""

    file_path: Path
    unit: int


def layout_chips(
    units: Sequence[int],
    active: int | None,
    metrics: ChipMetrics,
    *,
    left: int,
    right: int,
    top: int,
    height: int,
) -> ChipLayout:
    """Lay out the chips of ``units`` (ascending page numbers) from ``left`` to ``right``.

    A chip is placed only when it, and the ``+N`` text for the units left after it, fit before
    ``right``. Pure and deterministic: the same inputs give the same layout.
    """
    chips: list[ChipSpec] = []
    x = left
    for unit in units[:CHIPS_SHOWN]:
        width = metrics.text_width(metrics.chip_text(unit)) + 2 * CHIP_PAD_X
        remaining = len(units) - len(chips) - 1
        reserve = _more_width(metrics, remaining) + CHIP_GAP if remaining > 0 else 0
        if x + width + reserve > right:
            break
        chips.append(ChipSpec(unit, QRect(x, top, width, height)))
        x += width + CHIP_GAP
    hidden = len(units) - len(chips)
    more = None
    if hidden > 0:
        more = QRect(x, top, _more_width(metrics, hidden), height)
    return ChipLayout(
        chips=tuple(chips),
        hidden=hidden,
        active_hidden=_is_hidden(units, active, len(chips)),
        more=more,
    )


def chip_under(layout: ChipLayout, point: QPoint) -> int | None:
    """The unit of the chip under ``point`` (in the same coordinates as the rectangles)."""
    for chip in layout.chips:
        if chip.rect.contains(point):
            return chip.unit
    return None


def hit_for_unit(group: FileGroup, unit: int) -> SearchHit:
    """The hit that a page chip of ``group`` previews: its own hit when kept, else the best hit
    moved to ``unit`` (the snippet is then not the page's, and the preview finds the words)."""
    for hit in group.hits:
        if hit.unit_number == unit:
            return hit
    return replace(group.best, unit_number=unit, snippet="", highlights=(), highlight_kinds=())


def _more_width(metrics: ChipMetrics, count: int) -> int:
    return metrics.text_width(metrics.more_text(count))


def _is_hidden(units: Sequence[int], active: int | None, shown: int) -> bool:
    """True when ``active`` is one of ``units`` after the first ``shown``. ``units`` ascend."""
    if active is None:
        return False
    index = bisect_left(units, active)
    return shown <= index < len(units) and units[index] == active
