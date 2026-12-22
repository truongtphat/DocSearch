"""Shared frame of the settings sections (M5-T08, split in M14-T05, M14-T16).

A section is a widget with cards stacked in one column, at most ``CONTENT_MAX_WIDTH_PX`` wide and
left aligned. Each card title is a catalog key that is looked up again when the language changes.
Buttons keep their natural width (:func:`button_row`) and lists are only as tall as their rows
need, up to ``LIST_ROWS`` rows (:func:`fit_list_height`). The sections never write a file: they
forward every change to ``SettingsViewModel``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLayout,
    QListWidget,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.widgets.card import Card

# Shows the text of a catalog key under the sections, or clears the message for None.
ShowMessage = Callable[[str | None], None]
# One line of a card: a widget, or a layout such as :func:`button_row`.
SectionRow = QWidget | QLayout
CONTENT_MAX_WIDTH_PX = 720
LIST_ROWS = 4
ROW_PADDING_PX = 6  # the height of a row when a list has no row to measure yet


class SettingsSection(QWidget):
    """A column of titled cards; the page scrolls when the window is short."""

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._group_cards: list[tuple[Card, str]] = []
        self._column = QVBoxLayout(self)
        self.setMaximumWidth(CONTENT_MAX_WIDTH_PX)

    def add_group(self, title_key: str, rows: Sequence[SectionRow]) -> None:
        """Add a card holding ``rows`` in order; its title is looked up from ``title_key``."""
        card = Card("", self)
        for row in rows:
            if isinstance(row, QLayout):
                card.body().addLayout(row)
            else:
                card.body().addWidget(row)
        self._group_cards.append((card, title_key))
        self._column.addWidget(card)

    def finish_groups(self) -> None:
        """Close the column: the cards stay at the top when there is room to spare."""
        self._column.addStretch(1)

    def apply_card_titles(self) -> None:
        """Set every card title from the catalog in the current language."""
        for card, title_key in self._group_cards:
            card.set_title(self._catalog.t(title_key))


def button_row(*buttons: QWidget) -> QHBoxLayout:
    """The buttons at their natural width, left aligned in one row."""
    row = QHBoxLayout()
    for button in buttons:
        row.addWidget(button)
    row.addStretch(1)
    return row


def fit_list_height(view: QListWidget) -> None:
    """Make ``view`` as tall as its rows need, at most ``LIST_ROWS`` rows; more rows scroll."""
    row = view.sizeHintForRow(0)
    if row <= 0:
        row = view.fontMetrics().height() + ROW_PADDING_PX
    rows = min(max(view.count(), 1), LIST_ROWS)
    view.setFixedHeight(rows * row + 2 * view.frameWidth())


def select_data(combo: QComboBox, value: object) -> None:
    """Show the item whose data is ``value``; an unknown value leaves the combo as it is."""
    index = combo.findData(value)
    if index >= 0:
        combo.setCurrentIndex(index)


def scrolled(page: QWidget, parent: QWidget | None = None) -> QScrollArea:
    """``page`` inside a scroll area without a frame and without a horizontal scroll bar."""
    scroll = QScrollArea(parent)
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    scroll.setWidget(page)
    return scroll
