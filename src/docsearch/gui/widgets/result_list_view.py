"""The list view of the search page (M8-T12): a click on the arrow of a file row and the Right,
Left and Enter keys expand or collapse it. Everything else is the list view's own behaviour.

The view does not know the model: ``on_toggle(row, expanded)`` decides, and returns True when it
handled the request. ``expanded`` is True (expand), False (collapse) or None (toggle).
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QListView, QWidget

from docsearch.gui.widgets.row_paint import ARROW_ZONE_PX

ToggleRequest = Callable[[int, bool | None], bool]


class ResultListView(QListView):
    """A list view whose file rows open and close with the arrow, Right, Left and Enter."""

    def __init__(self, parent: QWidget | None, on_toggle: ToggleRequest) -> None:
        super().__init__(parent)
        self._on_toggle = on_toggle
        # Rows are as wide as the list: the text is elided, never scrolled sideways.
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def mousePressEvent(  # noqa: N802 - Qt name
        self, event: QMouseEvent
    ) -> None:
        """A left click in the arrow area toggles the file row; other clicks select as usual."""
        position = event.position()
        in_arrow = position.x() >= self.viewport().width() - ARROW_ZONE_PX
        index = self.indexAt(position.toPoint())
        if (
            in_arrow
            and index.isValid()
            and event.button() == Qt.MouseButton.LeftButton
            and self._on_toggle(index.row(), None)
        ):
            event.accept()
            return
        super().mousePressEvent(event)

    def keyPressEvent(  # noqa: N802 - Qt name
        self, event: QKeyEvent
    ) -> None:
        """Right expands, Left collapses, Enter toggles; an unhandled key goes to the list."""
        index = self.currentIndex()
        key = event.key()
        if (
            index.isValid()
            and key in _KEY_CHOICES
            and self._on_toggle(index.row(), _KEY_CHOICES[key])
        ):
            event.accept()
            return
        super().keyPressEvent(event)


# The toggle request of each key that expands or collapses a file row.
_KEY_CHOICES: dict[int, bool | None] = {
    Qt.Key.Key_Right.value: True,
    Qt.Key.Key_Left.value: False,
    Qt.Key.Key_Return.value: None,
    Qt.Key.Key_Enter.value: None,
}
