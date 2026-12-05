"""A white card with an optional title (M8-T03): the frame of every Overview and search panel.

The card is a ``QFrame`` with the dynamic property ``card`` set (the stylesheet paints it). The
title is a ``QLabel`` with property ``role="title"``; it is hidden when the title is empty.
:func:`format_count` is the one way numbers are shown by the chart widgets.
"""

from __future__ import annotations

from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from docsearch.gui.theme import TOKENS

BODY_SPACING_PX = 8


def format_count(value: int) -> str:
    """A whole number with thousands separators, e.g. ``4100`` -> ``"4,100"``."""
    return f"{value:,}"


class Card(QFrame):
    """A rounded panel with a title row and a body layout for the caller's widgets."""

    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setProperty("card", True)
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(
            TOKENS.padding, TOKENS.padding, TOKENS.padding, TOKENS.padding
        )
        self._layout.setSpacing(BODY_SPACING_PX)
        self._title = QLabel(self)
        self._title.setProperty("role", "title")
        self._layout.addWidget(self._title)
        self.set_title(title)

    def set_title(self, text: str) -> None:
        """Show ``text`` as the card title; an empty text hides the title row."""
        self._title.setText(text)
        self._title.setVisible(bool(text))

    def body(self) -> QVBoxLayout:
        """The layout under the title, where callers add their widgets."""
        return self._layout
