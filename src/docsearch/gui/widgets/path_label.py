"""A folder path in one line: elided in the middle when it is too long, the full path as tooltip.

The label is muted text (M14-T18). It never grows the layout it sits in: its size policy ignores
the text width, so a long path shortens instead of pushing the window wider.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget


class ElidedPathLabel(QLabel):
    """The path text, elided to the width of the label; ``full_text`` is never shortened."""

    def __init__(self, path: Path | str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full = str(path)
        self.setProperty("role", "muted")
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setToolTip(self._full)
        self._elide()

    def full_text(self) -> str:
        """The whole path, as it was given."""
        return self._full

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt name
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        width = max(self.width(), 1)
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, width))
