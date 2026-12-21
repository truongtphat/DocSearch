"""Page chip layout of a result card (M14-T10): pure logic with a fake width function, no painting.

The fake font is ten pixels per character, so every width below is easy to check by hand: the
chip ``Trang 7`` is 70 px wide plus its padding, and ``+2`` is 20 px.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, QRect

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.gui.widgets.chip_layout import (
    CHIP_GAP,
    CHIP_PAD_X,
    CHIPS_SHOWN,
    ChipLayout,
    chip_under,
    hit_for_unit,
    layout_chips,
)

pytestmark = pytest.mark.gui

CHAR_PX = 10
CHIP_TOP = 4
CHIP_HEIGHT = 20
LEFT = 0
PADDED_CHIP = 7 * CHAR_PX + 2 * CHIP_PAD_X  # "Trang 7" plus its padding: 82 px
MORE_PX = 2 * CHAR_PX  # "+2"
FILE = Path("Contracts") / "fictional-file.pdf"


class FakeMetrics:
    """The chip text is ``Trang N``, the ``+N`` text is ``+N``; ten pixels a character."""

    def chip_text(self, unit: int) -> str:
        return f"Trang {unit}"

    def more_text(self, count: int) -> str:
        return f"+{count}"

    def text_width(self, text: str) -> int:
        return len(text) * CHAR_PX


def _layout(
    units: tuple[int, ...], *, right: int, active: int | None = None, left: int = LEFT
) -> ChipLayout:
    return layout_chips(
        units,
        active,
        FakeMetrics(),
        left=left,
        right=right,
        top=CHIP_TOP,
        height=CHIP_HEIGHT,
    )


def _numbers(layout: ChipLayout) -> tuple[int, ...]:
    return tuple(chip.unit for chip in layout.chips)


def test_no_units_gives_no_chips_and_no_more_text() -> None:
    layout = _layout((), right=1000)

    assert layout.chips == ()
    assert layout.hidden == 0
    assert layout.more is None
    assert layout.active_hidden is False


def test_one_unit_is_one_chip_sized_by_its_text() -> None:
    layout = _layout((7,), right=1000, left=30)

    assert _numbers(layout) == (7,)
    assert layout.chips[0].rect == QRect(30, CHIP_TOP, PADDED_CHIP, CHIP_HEIGHT)
    assert layout.hidden == 0
    assert layout.more is None


def test_chips_that_fit_exactly_are_all_shown() -> None:
    right = 2 * PADDED_CHIP + CHIP_GAP

    layout = _layout((1, 2), right=right)

    assert _numbers(layout) == (1, 2)
    assert layout.chips[1].rect.right() + 1 == right
    assert layout.hidden == 0
    assert layout.more is None


def test_a_unit_that_does_not_fit_is_counted_in_more_text() -> None:
    # The second chip would end at 170 px, but the "+1" text after it needs 26 px more.
    right = 2 * PADDED_CHIP + CHIP_GAP

    layout = _layout((1, 2, 3), right=right)

    assert _numbers(layout) == (1,)
    assert layout.hidden == 2
    assert layout.more is not None
    assert layout.more.left() == PADDED_CHIP + CHIP_GAP
    assert layout.more.width() == MORE_PX


def test_three_units_all_get_a_chip_in_a_wide_row() -> None:
    layout = _layout((1, 2, 3), right=3 * PADDED_CHIP + 2 * CHIP_GAP + 1000)

    assert _numbers(layout) == (1, 2, 3)
    assert layout.hidden == 0


def test_more_than_eight_units_show_eight_chips_and_count_the_rest() -> None:
    units = tuple(range(1, 11))

    layout = _layout(units, right=10_000)

    assert _numbers(layout) == units[:CHIPS_SHOWN]
    assert layout.hidden == len(units) - CHIPS_SHOWN
    assert layout.more is not None
    assert layout.more.width() == MORE_PX


def test_a_narrow_row_hides_every_unit_and_the_more_text_is_at_the_left() -> None:
    layout = _layout((1, 2, 3), right=10, left=12)

    assert layout.chips == ()
    assert layout.hidden == 3
    assert layout.more is not None
    assert layout.more.left() == 12


def test_the_active_unit_among_the_hidden_is_reported_and_keeps_its_place() -> None:
    units = tuple(range(1, 11))

    layout = _layout(units, right=10_000, active=9)

    assert layout.active_hidden is True
    assert _numbers(layout) == units[:CHIPS_SHOWN]


def test_the_active_unit_among_the_shown_chips_is_not_hidden() -> None:
    layout = _layout(tuple(range(1, 11)), right=10_000, active=3)

    assert layout.active_hidden is False


def test_no_active_unit_is_never_hidden() -> None:
    assert _layout((1, 2, 3, 4, 5, 6, 7, 8, 9), right=10_000).active_hidden is False


def test_layout_is_deterministic() -> None:
    units = (3, 5, 8, 13, 21)

    assert _layout(units, right=200, active=8) == _layout(units, right=200, active=8)


def test_chip_under_a_point_returns_its_unit_and_elsewhere_none() -> None:
    layout = _layout((1, 2), right=1000)
    second = layout.chips[1].rect

    assert chip_under(layout, second.center()) == 2
    assert chip_under(layout, QPoint(second.right() + 5, second.center().y())) is None


def _group(units: tuple[int, ...]) -> FileGroup:
    hits = tuple(
        SearchHit(
            file_path=FILE,
            kind=FileKind.PDF,
            unit_label="page",
            unit_number=unit,
            snippet=f"text on page {unit}",
            highlights=(),
            source=TextSource.TEXT,
            ocr_confidence=None,
            score=1.0,
        )
        for unit in units
    )
    return FileGroup(
        file_path=FILE,
        kind=FileKind.PDF,
        needs_ocr=False,
        hit_count=len(units),
        units=units,
        best=hits[-1],
        hits=hits,
        score=1.0,
    )


def test_a_kept_hit_is_the_one_previewed_for_its_chip() -> None:
    group = _group((25, 27))

    assert hit_for_unit(group, 25) is group.hits[0]


def test_a_unit_without_a_kept_hit_gets_the_best_hit_moved_to_it() -> None:
    group = _group((25, 27))

    hit = hit_for_unit(group, 30)

    assert hit.unit_number == 30
    assert hit.file_path == FILE
    assert hit.snippet == ""
    assert hit.highlights == ()
    assert hit == replace(group.best, unit_number=30, snippet="", highlights=(), highlight_kinds=())
