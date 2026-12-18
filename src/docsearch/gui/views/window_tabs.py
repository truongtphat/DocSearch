"""Tab ids, their order and the Ctrl+1 … Ctrl+4 shortcuts of the main window (M14-T05).

The main window owns the pages; this module holds what does not need them: the names of the tabs,
the explicit order of the top bar, and the shortcuts that open the four named tabs.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QWidget

TAB_SEARCH: Final = "search"
TAB_INVOICES: Final = "invoices"
TAB_OVERVIEW: Final = "overview"
TAB_ACTIVITY: Final = "activity"  # temporary; it goes when the Activity tab is merged (M14-T15)
TAB_SETTINGS: Final = "settings"

# Left to right in the top bar: the four named tabs, then the Activity tab.
TAB_ORDER: Final[tuple[str, ...]] = (
    TAB_SEARCH,
    TAB_INVOICES,
    TAB_OVERVIEW,
    TAB_ACTIVITY,
    TAB_SETTINGS,
)

# Ctrl+1 … Ctrl+4 open the four named tabs, in the order of the top bar.
SHORTCUT_TABS: Final[tuple[tuple[str, str], ...]] = (
    ("Ctrl+1", TAB_SEARCH),
    ("Ctrl+2", TAB_INVOICES),
    ("Ctrl+3", TAB_OVERVIEW),
    ("Ctrl+4", TAB_SETTINGS),
)


def tab_rank(tab_id: str) -> int:
    """Position of ``tab_id`` in :data:`TAB_ORDER`; unknown tabs come after the known ones."""
    if tab_id in TAB_ORDER:
        return TAB_ORDER.index(tab_id)
    return len(TAB_ORDER)


def install_tab_shortcuts(
    parent: QWidget,
    show_tab: Callable[[str], None],
    has_tab: Callable[[str], bool],
) -> list[QShortcut]:
    """Make Ctrl+1 … Ctrl+4 show their tab; a shortcut whose page is missing does nothing."""
    return [
        _tab_shortcut(parent, sequence, tab_id, show_tab, has_tab)
        for sequence, tab_id in SHORTCUT_TABS
    ]


def _tab_shortcut(
    parent: QWidget,
    sequence: str,
    tab_id: str,
    show_tab: Callable[[str], None],
    has_tab: Callable[[str], bool],
) -> QShortcut:
    shortcut = QShortcut(QKeySequence(sequence), parent)

    def open_tab() -> None:
        if has_tab(tab_id):
            show_tab(tab_id)

    shortcut.activated.connect(open_tab)
    return shortcut
