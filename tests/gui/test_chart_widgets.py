"""Card, count and tile widgets of the Overview (M8-T03): renders, clicks.

The widget tests run offscreen; a render is "not blank" when a grid of sampled pixels holds more
than one colour.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from docsearch.gui.theme import TOKENS
from docsearch.gui.widgets.card import Card, format_count
from docsearch.gui.widgets.stat_tile import StatTile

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
