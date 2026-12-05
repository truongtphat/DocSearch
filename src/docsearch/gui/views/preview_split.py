"""The cards row of the search page (M5-T04; three cards since M8-T05).

The saved searches card is narrow and collapsible on the left, the results card is in the middle
and the preview card is on the right. The splitter lets the user move the dividers. A card may be
``None`` when the app does not offer that part. No business logic here.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QWidget

SAVED_STRETCH = 0
RESULTS_STRETCH = 2
PREVIEW_STRETCH = 3
SAVED_WIDTH_PX = 220
RESULTS_WIDTH_PX = 560
PREVIEW_WIDTH_PX = 680


def split_cards(saved: QWidget | None, results: QWidget, preview: QWidget | None) -> QSplitter:
    """A horizontal splitter: the saved card (collapsible), the results card, the preview card.

    Only the saved card may be collapsed; the results and preview cards keep their place.
    """
    splitter = QSplitter(Qt.Orientation.Horizontal)
    panes: list[tuple[QWidget, int, int, bool]] = []
    if saved is not None:
        panes.append((saved, SAVED_STRETCH, SAVED_WIDTH_PX, True))
    panes.append((results, RESULTS_STRETCH, RESULTS_WIDTH_PX, False))
    if preview is not None:
        panes.append((preview, PREVIEW_STRETCH, PREVIEW_WIDTH_PX, False))
    for index, (widget, stretch, _width, collapsible) in enumerate(panes):
        splitter.addWidget(widget)
        splitter.setStretchFactor(index, stretch)
        splitter.setCollapsible(index, collapsible)
    splitter.setSizes([width for _widget, _stretch, width, _collapsible in panes])
    return splitter
