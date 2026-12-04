"""Layout of the search window's centre: the result list and the preview side by side (M5-T04).

The list keeps the left side and the larger share of the width; the preview is on the right.
The splitter lets the user move the divider. No business logic here.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QWidget

LIST_STRETCH = 2
PREVIEW_STRETCH = 3


def split_results_and_preview(results: QWidget, preview: QWidget) -> QSplitter:
    """A horizontal splitter: ``results`` on the left, ``preview`` on the right."""
    splitter = QSplitter(Qt.Orientation.Horizontal)
    splitter.addWidget(results)
    splitter.addWidget(preview)
    splitter.setStretchFactor(0, LIST_STRETCH)
    splitter.setStretchFactor(1, PREVIEW_STRETCH)
    return splitter
