"""The cards row of the search page (M5-T04; three cards since M8-T05; folder pane since M14-T09).

The folder pane is the leftmost card (M14-T09), then the saved searches card is narrow and
collapsible, the results card is in the middle and the preview card is on the right. The splitter
lets the user move the dividers; the widths the user had are passed in ``sizes``. A card may be
``None`` when the app does not offer that part. No business logic here.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QWidget

FOLDER_STRETCH = 0
SAVED_STRETCH = 0
RESULTS_STRETCH = 2
PREVIEW_STRETCH = 3
FOLDER_WIDTH_PX = 240
SAVED_WIDTH_PX = 220
RESULTS_WIDTH_PX = 560
PREVIEW_WIDTH_PX = 680


def split_cards(
    saved: QWidget | None,
    results: QWidget,
    preview: QWidget | None,
    *,
    folder: QWidget | None = None,
    sizes: Sequence[int] = (),
) -> QSplitter:
    """A horizontal splitter: the folder pane, the saved card (collapsible), the results card and
    the preview card. ``sizes`` are the widths of the cards left to right, when they were saved
    for this layout; any other list gives the default widths.

    Only the folder and saved cards may be collapsed; the results and preview cards keep their
    place.
    """
    splitter = QSplitter(Qt.Orientation.Horizontal)
    panes: list[tuple[QWidget, int, int, bool]] = []
    if folder is not None:
        panes.append((folder, FOLDER_STRETCH, FOLDER_WIDTH_PX, True))
    if saved is not None:
        panes.append((saved, SAVED_STRETCH, SAVED_WIDTH_PX, True))
    panes.append((results, RESULTS_STRETCH, RESULTS_WIDTH_PX, False))
    if preview is not None:
        panes.append((preview, PREVIEW_STRETCH, PREVIEW_WIDTH_PX, False))
    for index, (widget, stretch, _width, collapsible) in enumerate(panes):
        splitter.addWidget(widget)
        splitter.setStretchFactor(index, stretch)
        splitter.setCollapsible(index, collapsible)
    splitter.setSizes(_sizes_for(sizes, [width for _widget, _stretch, width, _c in panes]))
    return splitter


def _sizes_for(saved: Sequence[int], defaults: list[int]) -> list[int]:
    """The saved widths when they fit the layout (one per card, none negative, not all zero)."""
    fits = len(saved) == len(defaults) and all(size >= 0 for size in saved) and sum(saved) > 0
    return list(saved) if fits else defaults
