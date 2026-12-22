"""A label that shortens its text to its width, and the size helpers of a narrow control row."""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from docsearch.gui.theme import TOKENS

HEIGHT_PADDING_PX: Final = 8


class ElidedLabel(QLabel):
    """A label that shows its text elided to its width; :attr:`full_text` is the whole text."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self._full = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)

    @property
    def full_text(self) -> str:
        """The text as it was set, before any eliding."""
        return self._full

    def set_full_text(self, text: str) -> None:
        """Set the text; it is elided to the width of the label."""
        self._full = text
        self._apply()

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """No minimum width: the text is elided to whatever width the toolbar gets."""
        return QSize(0, super().minimumSizeHint().height())

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt name
        """Elide again to the new width."""
        super().resizeEvent(event)
        self._apply()

    def _apply(self) -> None:
        width = max(0, self.width())
        self.setText(self.fontMetrics().elidedText(self._full, Qt.TextElideMode.ElideMiddle, width))


def font_min_height(widget: QWidget) -> int:
    """A control is never shorter than the font needs (the diacritic rule, M14-T02)."""
    return max(TOKENS.button_small_height, widget.fontMetrics().height() + HEIGHT_PADDING_PX)


def make_shrinkable(widget: QWidget) -> None:
    """Let ``widget`` shrink below its text width, so the minimum width of its row stays small."""
    policy = widget.sizePolicy()
    policy.setHorizontalPolicy(QSizePolicy.Policy.Ignored)
    widget.setSizePolicy(policy)
