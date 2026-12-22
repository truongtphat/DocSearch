"""The cards row of the search page (M5-T04; three cards since M8-T05; folder pane since M14-T09;
the Searches card was removed in M14-T26).

The folder pane is the leftmost card (M14-T09), then the results card, then the preview card. The
splitter lets the user move the dividers; the widths the user had are passed in ``sizes``. A card
may be ``None`` when the app does not offer that part. No business logic here.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QSplitter, QWidget

FOLDER_STRETCH = 0
RESULTS_STRETCH = 2
PREVIEW_STRETCH = 3
FOLDER_WIDTH_PX = 240
RESULTS_WIDTH_PX = 560
PREVIEW_WIDTH_PX = 900
# Widths saved before M14-T26 had four cards: folder, Searches, results, preview.
OLD_CARD_COUNT = 4


def split_cards(
    results: QWidget,
    preview: QWidget | None,
    *,
    folder: QWidget | None = None,
    sizes: Sequence[int] = (),
) -> QSplitter:
    """A horizontal splitter: the folder pane, the results card and the preview card. ``sizes``
    are the widths of the cards left to right, when they were saved for this layout; any other
    list gives the default widths (see :func:`card_sizes`).

    Only the folder card may be collapsed; the results and preview cards keep their place.
    """
    splitter = QSplitter(Qt.Orientation.Horizontal)
    panes: list[tuple[QWidget, int, int, bool]] = []
    if folder is not None:
        panes.append((folder, FOLDER_STRETCH, FOLDER_WIDTH_PX, True))
    panes.append((results, RESULTS_STRETCH, RESULTS_WIDTH_PX, False))
    if preview is not None:
        panes.append((preview, PREVIEW_STRETCH, PREVIEW_WIDTH_PX, False))
    for index, (widget, stretch, _width, collapsible) in enumerate(panes):
        splitter.addWidget(widget)
        splitter.setStretchFactor(index, stretch)
        splitter.setCollapsible(index, collapsible)
    splitter.setSizes(card_sizes(sizes, [width for _widget, _stretch, width, _c in panes]))
    return splitter


def card_sizes(saved: Sequence[int], defaults: list[int]) -> list[int]:
    """The widths to use: the saved ones when they fit the layout, else the defaults.

    A list saved with the old four cards drops the Searches width and adds it to the preview, so
    the widths the user had stay as they were. The saved widths must fit (one per card, none
    negative, not all zero).
    """
    if any(size < 0 for size in saved):
        return defaults
    widths = _without_searches(saved)
    fits = len(widths) == len(defaults) and sum(widths) > 0
    return list(widths) if fits else defaults


def _without_searches(saved: Sequence[int]) -> list[int]:
    """The saved widths of the three current cards; the old four-card list is converted."""
    if len(saved) != OLD_CARD_COUNT:
        return list(saved)
    folder, searches, results, preview = saved
    return [folder, results, preview + searches]
