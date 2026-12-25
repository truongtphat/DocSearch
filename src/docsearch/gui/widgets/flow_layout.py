"""A layout that runs its widgets from left to right and wraps them onto the next line (M15-T36).

The filter row of the Invoices tab holds more widgets than fit beside each other at 1280 pixels.
A row of this layout keeps every widget whole: when the width is not enough, the widgets that do
not fit start a new line below. Each widget is centred vertically in its line, a hidden widget
takes no space, and a trailing widget (added with ``trailing=True``) is pushed to the right edge
while the whole row fits on one line. Its minimum width is the widest visible widget, so it never
forces the window wider. Only geometry is computed here; no text and no rule lives in this module.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout, QLayoutItem, QWidget, QWidgetItem

DEFAULT_SPACING_PX: Final = 8


@dataclass(frozen=True)
class _Placed:
    """One visible item of a line, with the size it takes and whether it sits at the right end."""

    item: QLayoutItem
    size: QSize
    trailing: bool


class FlowLayout(QLayout):
    """Widgets from left to right; a widget that does not fit starts the next line."""

    def __init__(self, parent: QWidget | None = None, spacing: int = DEFAULT_SPACING_PX) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._trailing: set[int] = set()
        self._spacing = spacing

    def addItem(self, item: QLayoutItem) -> None:  # noqa: N802 - Qt name
        """Add an item at the end of the row."""
        self._items.append(item)

    def addWidget(self, widget: QWidget, *, trailing: bool = False) -> None:  # noqa: N802 - Qt name
        """Add a widget at the end of the row; the layout takes its place. A trailing widget goes
        to the right edge when the row fits on one line."""
        self.addChildWidget(widget)
        item = QWidgetItem(widget)
        self._items.append(item)
        if trailing:
            self._trailing.add(id(item))

    def count(self) -> int:
        """The number of items in the layout."""
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:  # noqa: N802 - Qt name
        """The item at ``index``, or None outside the layout."""
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:  # noqa: N802 - Qt name
        """Remove and return the item at ``index``, or None outside the layout."""
        if not 0 <= index < len(self._items):
            return None
        item = self._items.pop(index)
        self._trailing.discard(id(item))
        return item

    def spacing(self) -> int:
        """The space between two widgets, on a line and between lines."""
        return self._spacing

    def expandingDirections(self) -> Qt.Orientation:  # noqa: N802 - Qt name
        """The row takes no extra width: it only needs the space of its widgets."""
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802 - Qt name
        """The height depends on the width: more lines when narrower."""
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802 - Qt name
        """The height the layout needs when it is ``width`` wide."""
        margins = self.contentsMargins()
        inner = QRect(0, 0, width - margins.left() - margins.right(), 0)
        return self._place(inner, test_only=True) + margins.top() + margins.bottom()

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802 - Qt name
        """Place the widgets in ``rect``, wrapping them where the width ends."""
        super().setGeometry(rect)
        margins = self.contentsMargins()
        inner = rect.adjusted(margins.left(), margins.top(), -margins.right(), -margins.bottom())
        self._place(inner, test_only=False)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt name
        """The size of the row as one line of its widgets."""
        return self.minimumSize()

    def minimumSize(self) -> QSize:  # noqa: N802 - Qt name
        """The widest visible widget and the margins: each widget fits on a line of its own."""
        width = 0
        height = 0
        for item in self._visible():
            size = item.minimumSize()
            width = max(width, size.width())
            height = max(height, size.height())
        margins = self.contentsMargins()
        horizontal = margins.left() + margins.right()
        vertical = margins.top() + margins.bottom()
        return QSize(width + horizontal, height + vertical)

    def _visible(self) -> list[QLayoutItem]:
        return [item for item in self._items if not item.isEmpty()]

    def _size_in(self, item: QLayoutItem, width: int) -> QSize:
        """The size of ``item`` on a line of ``width``; a wider item takes the line's width."""
        fitted = min(item.sizeHint().width(), width)
        if item.hasHeightForWidth():
            return QSize(fitted, item.heightForWidth(fitted))
        return QSize(fitted, item.sizeHint().height())

    def _lines(self, width: int) -> list[list[_Placed]]:
        """The visible items cut into lines that fit ``width``, in order."""
        lines: list[list[_Placed]] = []
        line: list[_Placed] = []
        used = 0
        for item in self._visible():
            size = self._size_in(item, width)
            if line and used + self._spacing + size.width() > width:
                lines.append(line)
                line = []
                used = 0
            used = size.width() if not line else used + self._spacing + size.width()
            line.append(_Placed(item, size, id(item) in self._trailing))
        if line:
            lines.append(line)
        return lines

    def _place(self, area: QRect, *, test_only: bool) -> int:
        """Put each line in ``area`` (top to bottom), each widget centred in its line; return the
        height used. ``test_only`` only measures. A trailing widget on a single line moves right."""
        lines = self._lines(area.width())
        y = area.y()
        for line in lines:
            shift = self._trailing_shift(area, line) if len(lines) == 1 else 0
            y = self._place_line(area, line, y, shift, test_only=test_only)
        return y - self._spacing - area.y() if lines else 0

    def _trailing_shift(self, area: QRect, line: list[_Placed]) -> int:
        """How far the trailing widgets of a one-line row move right to meet the right edge."""
        used = sum(placed.size.width() for placed in line) + self._spacing * (len(line) - 1)
        return max(0, area.width() - used)

    def _place_line(
        self, area: QRect, line: list[_Placed], y: int, shift: int, *, test_only: bool
    ) -> int:
        """Place one line at ``y``; return the y below it (the spacing included)."""
        x = area.x()
        line_height = max(placed.size.height() for placed in line)
        moved = False
        for placed in line:
            if placed.trailing and not moved:
                x += shift  # the trailing group moves once, from its first widget on
                moved = True
            top = y + (line_height - placed.size.height()) // 2
            if not test_only:
                placed.item.setGeometry(QRect(QPoint(x, top), placed.size))
            x += placed.size.width() + self._spacing
        return y + line_height + self._spacing
