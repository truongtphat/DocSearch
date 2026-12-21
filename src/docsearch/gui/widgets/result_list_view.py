"""The list view of the search page (M8-T12): a click on the arrow of a file row and the Right,
Left and Enter keys expand or collapse it. Everything else is the list view's own behaviour.

The view does not know the model: ``on_toggle(row, expanded)`` decides, and returns True when it
handled the request. ``expanded`` is True (expand), False (collapse) or None (toggle).
A click on a page chip of a file card (M14-T10) selects the row and calls ``on_chip(row, unit)``.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QModelIndex, QPoint, Qt
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QListView, QWidget

from docsearch.gui.widgets.result_delegate import HitDelegate
from docsearch.gui.widgets.row_paint import ARROW_ZONE_PX

ToggleRequest = Callable[[int, bool | None], bool]
ChipRequest = Callable[[int, int], None]


class ResultListView(QListView):
    """A list view whose file rows open and close with the arrow, Right, Left and Enter."""

    def __init__(
        self,
        parent: QWidget | None,
        on_toggle: ToggleRequest,
        *,
        on_chip: ChipRequest | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_toggle = on_toggle
        self._on_chip = on_chip
        # Rows are as wide as the list: the text is elided, never scrolled sideways.
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def mousePressEvent(  # noqa: N802 - Qt name
        self, event: QMouseEvent
    ) -> None:
        """A left click in the arrow area toggles the file row; other clicks select as usual."""
        position = event.position()
        in_arrow = position.x() >= self.viewport().width() - ARROW_ZONE_PX
        index = self.indexAt(position.toPoint())
        if event.button() == Qt.MouseButton.LeftButton and index.isValid():
            if in_arrow and self._on_toggle(index.row(), None):
                event.accept()
                return
            if self._click_chip(index, position.toPoint()):
                event.accept()
                return
        super().mousePressEvent(event)

    def _click_chip(self, index: QModelIndex, point: QPoint) -> bool:
        """A click on a page chip of a file card: select the row and show that page."""
        delegate = self.itemDelegate()
        if self._on_chip is None or not isinstance(delegate, HitDelegate):
            return False
        unit = delegate.chip_at(index, self.visualRect(index), point, self.font())
        if unit is None:
            return False
        self.setCurrentIndex(index)
        self._on_chip(index.row(), unit)
        return True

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
