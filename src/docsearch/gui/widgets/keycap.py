"""Keycaps: a key name drawn like a key, and a row of them for a shortcut (M14-T04, plan 4.2).

The keys come from the caller (``("Ctrl", "Alt", "F")``); the row adds a ``+`` between them. The
accessible name of a row is the keys joined the same way, e.g. ``"Ctrl+Alt+F"``.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from docsearch.gui.widgets.polish import set_properties

SEPARATOR: Final = "+"


class Keycap(QLabel):
    """One key name, styled with ``role="keycap"`` (monospace, bordered)."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        set_properties(self, {"role": "keycap"})
        self.setAccessibleName(text)


class KeycapRow(QWidget):
    """Keycaps in a row with a ``+`` label between them."""

    def __init__(self, keys: Sequence[str], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        for index, key in enumerate(keys):
            if index:
                layout.addWidget(QLabel(SEPARATOR, self))
            layout.addWidget(Keycap(key, self))
        self.setAccessibleName(SEPARATOR.join(keys))
