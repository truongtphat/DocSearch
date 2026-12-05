"""Chart and tile widgets of the Overview (M8-T03): angle and bar helpers, renders, clicks.

The helpers are pure and need no Qt. The widget tests run offscreen; a render is "not blank" when
a grid of sampled pixels holds more than one colour.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.bar_chart import BarChart, bar_lengths
from docsearch.gui.widgets.card import Card, format_count
from docsearch.gui.widgets.donut_chart import DonutChart, Slice, slice_spans
from docsearch.gui.widgets.stat_tile import StatTile

FULL = -5760
STEP = 4
SIZE = (400, 220)


def _sampled_colours(widget: QWidget) -> set[int]:
    """The ARGB values of every ``STEP``-th pixel of ``widget``'s render."""
    image: QImage = widget.grab().toImage()
    return {
        image.pixel(x, y)
        for x in range(0, image.width(), STEP)
        for y in range(0, image.height(), STEP)
    }


def _distinct_colours(widget: QWidget) -> int:
    """How many different colours a grid of pixels in ``widget`` shows."""
    return len(_sampled_colours(widget))


def test_format_count_groups_thousands() -> None:
    assert format_count(4100) == "4,100"
    assert format_count(0) == "0"


def test_slice_spans_two_equal_slices() -> None:
    assert slice_spans([1, 1]) == [(1440, -2880), (-1440, -2880)]


def test_slice_spans_sum_to_full_circle_with_zero_slice() -> None:
    spans = slice_spans([3, 0, 7])
    assert sum(span for _, span in spans) == FULL
    assert spans[1][1] == 0


def test_slice_spans_remainder_goes_to_last_non_zero() -> None:
    spans = slice_spans([1] * 7)
    assert [span for _, span in spans[:-1]] == [-822] * 6
    assert spans[-1][1] == -828
    assert sum(span for _, span in spans) == FULL


def test_slice_spans_zero_total_takes_no_arc() -> None:
    assert slice_spans([0, 0]) == [(1440, 0), (1440, 0)]
    assert slice_spans([]) == []


def test_bar_lengths_scale_to_the_largest_value() -> None:
    assert bar_lengths([10, 5, 0], 200) == [200, 100, 0]


def test_bar_lengths_all_zero_gives_no_bars() -> None:
    assert bar_lengths([0, 0], 200) == [0, 0]
    assert bar_lengths([], 200) == []


def test_donut_renders_non_blank(qtbot: QtBot) -> None:
    donut = DonutChart()
    qtbot.addWidget(donut)
    donut.resize(*SIZE)
    donut.set_data([Slice("PDF", 4100), Slice("Word", 980)], "Files")
    assert _distinct_colours(donut) > 1
    assert donut.accessibleName() == "PDF 4,100; Word 980"


def test_empty_donut_renders_grey_ring(qtbot: QtBot) -> None:
    donut = DonutChart()
    qtbot.addWidget(donut)
    donut.resize(*SIZE)
    donut.set_data([])
    assert donut.total() == 0
    assert qcolor(TOKENS.border).rgba() in _sampled_colours(donut)


def test_bar_chart_renders_non_blank(qtbot: QtBot) -> None:
    bars = BarChart()
    qtbot.addWidget(bars)
    bars.resize(*SIZE)
    bars.set_data([Slice("Scanned", 12), Slice("Password", 3)], empty_text="Nothing")
    assert _distinct_colours(bars) > 1
    assert bars.accessibleName() == "Scanned 12; Password 3"


def test_empty_bar_chart_shows_only_caller_text(qtbot: QtBot) -> None:
    bars = BarChart()
    qtbot.addWidget(bars)
    bars.resize(*SIZE)
    bars.set_data([], empty_text="Nothing to show")
    assert bars.accessibleName() == ""
    chart_colours = {qcolor(colour).rgba() for colour in TOKENS.chart}
    assert not chart_colours & _sampled_colours(bars)


def test_stat_tile_renders_and_reports_values(qtbot: QtBot) -> None:
    tile = StatTile(TOKENS.purple)
    qtbot.addWidget(tile)
    tile.resize(*SIZE)
    tile.set_values("Files", 5000, "all types")
    assert tile.label() == "Files"
    assert tile.value() == 5000
    assert tile.accessibleName() == "Files; 5,000; all types"
    assert _distinct_colours(tile) > 1


def test_stat_tile_emits_clicked_on_left_click(qtbot: QtBot) -> None:
    tile = StatTile(TOKENS.blue)
    qtbot.addWidget(tile)
    tile.resize(*SIZE)
    clicks: list[int] = []
    tile.clicked.connect(lambda: clicks.append(1))
    QTest.mouseClick(tile, Qt.MouseButton.LeftButton)
    assert clicks == [1]
    assert tile.cursor().shape() == Qt.CursorShape.PointingHandCursor


def test_card_has_card_property_and_title_role(qtbot: QtBot) -> None:
    card = Card("Files by type")
    qtbot.addWidget(card)
    assert card.property("card") is True
    labels = [label for label in card.findChildren(QLabel) if label.property("role") == "title"]
    assert len(labels) == 1
    assert labels[0].text() == "Files by type"


def test_card_without_title_hides_title_row(qtbot: QtBot) -> None:
    card = Card()
    qtbot.addWidget(card)
    card.set_title("")
    titles = [label for label in card.findChildren(QLabel) if label.property("role") == "title"]
    assert titles[0].isHidden()
    card.set_title("Overview")
    assert not titles[0].isHidden()
