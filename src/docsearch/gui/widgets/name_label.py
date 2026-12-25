"""A file name in a header: on one line when the line is wide enough for it, broken at its break
points only when it is longer than the line (M15-T36, fix round 2).

A plain wrapping label asks for a balanced width, so a short name broke in the middle of a word
although the line had room. This label asks for the width of its text on one line; a layout gives
it less only when the name does not fit, and then it wraps. The text is never changed here.
"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QWidget


class NameLabel(QLabel):
    """The name as one line of text when it fits, wrapped at its break points otherwise."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """The width of the text on one line and the height of one line."""
        metrics = self.fontMetrics()
        return QSize(metrics.horizontalAdvance(self.text()), metrics.height())
