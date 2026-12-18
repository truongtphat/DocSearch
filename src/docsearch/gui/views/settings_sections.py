"""Shared frame of the settings sections (M5-T08, split in M14-T05).

A section is a widget with cards stacked in one column. Each card title is a catalog key that is
looked up again when the language changes. The sections never write a file: they forward every
change to ``SettingsViewModel``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QFrame, QScrollArea, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.widgets.card import Card

# Shows the text of a catalog key under the sections, or clears the message for None.
ShowMessage = Callable[[str | None], None]


class SettingsSection(QWidget):
    """A column of titled cards; the page scrolls when the window is short."""

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._group_cards: list[tuple[Card, str]] = []
        self._column = QVBoxLayout(self)

    def add_group(self, title_key: str, widgets: Sequence[QWidget]) -> None:
        """Add a card holding ``widgets`` in order; its title is looked up from ``title_key``."""
        card = Card("", self)
        for widget in widgets:
            card.body().addWidget(widget)
        self._group_cards.append((card, title_key))
        self._column.addWidget(card)

    def finish_groups(self) -> None:
        """Close the column: the cards stay at the top when there is room to spare."""
        self._column.addStretch(1)

    def apply_card_titles(self) -> None:
        """Set every card title from the catalog in the current language."""
        for card, title_key in self._group_cards:
            card.set_title(self._catalog.t(title_key))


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
