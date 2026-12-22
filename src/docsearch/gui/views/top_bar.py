"""The top bar of the main window (M8-T04, rebuilt in M14-T05).

Left to right: app name, the tab buttons, a stretch, the Offline pill, the AI agents badge, the
``VI | EN`` language toggle and the Help (?) button. The bar is 48 px high. It draws the tabs it is
given and reports the id of the tab chosen; it knows no pages (the main window switches them).
Texts come from the catalog; the look comes from the stylesheet (object name ``TopBar``, the
``tab`` and ``current`` properties of the tab buttons).
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QToolButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    HELP_BUTTON,
    LANGUAGE_TOGGLE,
    TAB_INVOICES_BUTTON,
    TAB_OVERVIEW_BUTTON,
    TAB_SEARCH_BUTTON,
    TAB_SETTINGS_BUTTON,
)
from docsearch.gui.views.window_tabs import (
    TAB_INVOICES,
    TAB_OVERVIEW,
    TAB_SEARCH,
    TAB_SETTINGS,
    tab_rank,
)
from docsearch.gui.widgets.lang_toggle import LanguageToggle
from docsearch.gui.widgets.pill import StatusPill, Tone

TOP_BAR_HEIGHT_PX: Final = 48
HELP_KEY = "topbar.help"
# The object name of each tab button (the feature-map test finds them by name).
TAB_BUTTON_NAMES: Final[dict[str, str]] = {
    TAB_SEARCH: TAB_SEARCH_BUTTON,
    TAB_INVOICES: TAB_INVOICES_BUTTON,
    TAB_OVERVIEW: TAB_OVERVIEW_BUTTON,
    TAB_SETTINGS: TAB_SETTINGS_BUTTON,
}
HELP_TIP_KEY = "topbar.help_tip"
OFFLINE_KEY = "topbar.offline"
OFFLINE_TIP_KEY = "topbar.offline_tip"
BADGE_TIP_KEY = "agents.badge_tip"


class TopBar(QFrame):
    """App name, the tab buttons, the Offline pill, the agents badge, language and help."""

    tab_chosen = Signal(str)
    help_clicked = Signal()
    badge_clicked = Signal()

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self.setFixedHeight(TOP_BAR_HEIGHT_PX)
        self._catalog = catalog
        self._title = QLabel(self)
        self._title.setProperty("role", "title")
        self._title_key = "app.title"
        self._tab_buttons: dict[str, QPushButton] = {}
        self._tab_keys: dict[str, str] = {}
        self._order: list[str] = []
        self._tab_row = QHBoxLayout()
        self.offline_pill = StatusPill("", Tone.SUCCESS, self)
        self.agents_badge = QToolButton(self)
        self.agents_badge.setObjectName("AgentsBadge")
        self.agents_badge.setVisible(False)
        self._badge_count = 0
        self.agents_badge.clicked.connect(lambda _checked=False: self.badge_clicked.emit())
        self.language_toggle = LanguageToggle(catalog, self)
        self.language_toggle.setObjectName(LANGUAGE_TOGGLE)
        self.help_button = QToolButton(self)
        self.help_button.setObjectName(HELP_BUTTON)
        self.help_button.clicked.connect(lambda _checked=False: self.help_clicked.emit())
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.addWidget(self._title)
        layout.addLayout(self._tab_row)
        layout.addStretch(1)
        layout.addWidget(self.offline_pill)
        layout.addWidget(self.agents_badge)
        layout.addWidget(self.language_toggle)
        layout.addWidget(self.help_button)
        catalog.subscribe(self.apply_texts)
        self.apply_texts()

    def add_tab(self, tab_id: str, text_key: str, *, first: bool = False) -> None:
        """Add a tab button in the order of :data:`TAB_ORDER`; ``first`` puts it before all."""
        if tab_id in self._tab_buttons:
            raise ValueError(f"the tab {tab_id!r} is already in the top bar")
        button = QPushButton(self)
        button.setObjectName(TAB_BUTTON_NAMES.get(tab_id, ""))
        button.setProperty("tab", True)
        button.setProperty("current", False)
        button.clicked.connect(lambda _checked=False, tab=tab_id: self.tab_chosen.emit(tab))
        self._tab_buttons[tab_id] = button
        self._tab_keys[tab_id] = text_key
        position = 0 if first else self._position_for(tab_id)
        self._order.insert(position, tab_id)
        self._tab_row.insertWidget(position, button)
        button.setText(self._catalog.t(text_key))

    def _position_for(self, tab_id: str) -> int:
        """The index before the first tab that ranks after ``tab_id`` (the end when none does)."""
        rank = tab_rank(tab_id)
        for position, other in enumerate(self._order):
            if tab_rank(other) > rank:
                return position
        return len(self._order)

    def tab_ids(self) -> tuple[str, ...]:
        """The tab ids in the order their buttons are drawn, left to right."""
        return tuple(self._order)

    def tab_button(self, tab_id: str) -> QPushButton:
        """The button of ``tab_id`` (tests click it; the window uses the signal)."""
        return self._tab_buttons[tab_id]

    def set_current(self, tab_id: str) -> None:
        """Mark the button of ``tab_id`` as the current tab; the others are not."""
        for name, button in self._tab_buttons.items():
            button.setProperty("current", name == tab_id)
            button.style().unpolish(button)
            button.style().polish(button)

    def set_badge(self, count: int, tip: str) -> None:
        """Show the AI agents badge with ``count`` (hidden at 0) and its tooltip ``tip``."""
        self._badge_count = count
        self.agents_badge.setText(str(count))
        self.agents_badge.setToolTip(tip)
        self.agents_badge.setVisible(count > 0)

    def apply_texts(self) -> None:
        """Set the texts of the app name, the tabs, the Offline pill, the badge and help."""
        self._title.setText(self._catalog.t(self._title_key))
        for tab_id, button in self._tab_buttons.items():
            button.setText(self._catalog.t(self._tab_keys[tab_id]))
        self.offline_pill.set_text(self._catalog.t(OFFLINE_KEY))
        self.offline_pill.setToolTip(self._catalog.t(OFFLINE_TIP_KEY))
        self.help_button.setText(self._catalog.t(HELP_KEY))
        self.help_button.setToolTip(self._catalog.t(HELP_TIP_KEY))
        self.agents_badge.setToolTip(self._catalog.t(BADGE_TIP_KEY, count=self._badge_count))
