"""The row of a list and the page pane beside it (M15-T23, shared by the Invoices tab in M15-T36).

The list and the detail sit on the left, the page pane on the right: 3 parts of the width to 2 when
the page first shows. Only widgets are placed here; no rule lives in this module.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QWidget

LIST_WIDTH_STRETCH: Final = 3
PAGE_STRETCH: Final = 2  # the list and the detail take 3 parts of the width, the page 2
# A record opens with its header and its first field, all four lines, in view at 1366 x 768 with
# the app's fonts: at least this many pixels below the list, or 2 parts of 5 of the height when
# that is more (M15-T36, fix round 2: 320 cut the last line of the first field).
RECORD_DETAIL_MIN: Final = 356


def default_split(total: int) -> list[int]:
    """The widths of the list (left) and the page pane (right): 3 parts to 2 of ``total``."""
    left = total * LIST_WIDTH_STRETCH // (LIST_WIDTH_STRETCH + PAGE_STRETCH)
    return [left, total - left]


def record_split(total: int) -> list[int]:
    """The heights of the list (above) and of a record (below) for a height of ``total``."""
    detail = min(total, max(RECORD_DETAIL_MIN, total * 2 // 5))
    return [total - detail, detail]


def beside_pane(left: QWidget, pane: QWidget, parent: QWidget) -> QSplitter:
    """A row with ``left`` and ``pane``; neither part can be collapsed to nothing."""
    row = QSplitter(Qt.Orientation.Horizontal, parent)
    row.addWidget(left)
    row.addWidget(pane)
    row.setStretchFactor(0, LIST_WIDTH_STRETCH)
    row.setStretchFactor(1, PAGE_STRETCH)
    row.setCollapsible(0, False)
    row.setCollapsible(1, False)
    return row
