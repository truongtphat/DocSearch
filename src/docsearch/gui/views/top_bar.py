"""The top bar of the main window (M8-T04): app name, tab buttons, settings and language.

The bar draws the tabs it is given and reports the id of the tab chosen; it knows no pages (the
main window switches them). The settings gear reports a click; the language button opens the
language menu of the catalog; the Help (?) button reports a click (M8-T15). Texts come from
the catalog; the look comes from the stylesheet (object name ``TopBar``, the ``tab`` and
``current`` properties of the tab buttons). The AI agents badge (M12-T06) sits before the gear
and shows the number of agent apps waiting for approval.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QToolButton,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.widgets.language_menu import LanguageMenu

SETTINGS_KEY = "menu.settings"
LANGUAGE_KEY = "menu.language"
HELP_KEY = "topbar.help"
HELP_TIP_KEY = "topbar.help_tip"


class TopBar(QFrame):
    """App name, the tab buttons, the settings gear and the language button, left to right."""

    tab_chosen = Signal(str)
    settings_clicked = Signal()
    help_clicked = Signal()
    badge_clicked = Signal()

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopBar")
        self._catalog = catalog
        self._title = QLabel(self)
        self._title.setProperty("role", "title")
        self._title_key = "app.title"
        self._tab_buttons: dict[str, QPushButton] = {}
        self._tab_keys: dict[str, str] = {}
        self._order: list[str] = []
        self._tab_row = QHBoxLayout()
        self.agents_badge = QToolButton(self)
        self.agents_badge.setObjectName("AgentsBadge")
        self.agents_badge.setVisible(False)
        self.agents_badge.clicked.connect(lambda _checked=False: self.badge_clicked.emit())
        self.settings_button = QToolButton(self)
        self.settings_button.clicked.connect(lambda _checked=False: self.settings_clicked.emit())
        self.language_button = QToolButton(self)
        self.language_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        language_menu = QMenu(self.language_button)
        self.language_button.setMenu(language_menu)
        self._language = LanguageMenu(language_menu, catalog)
        self.help_button = QToolButton(self)
        self.help_button.clicked.connect(lambda _checked=False: self.help_clicked.emit())
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.addWidget(self._title)
        layout.addLayout(self._tab_row)
        layout.addStretch(1)
        layout.addWidget(self.agents_badge)
        layout.addWidget(self.settings_button)
        layout.addWidget(self.language_button)
        layout.addWidget(self.help_button)
        catalog.subscribe(self.apply_texts)
        self.apply_texts()

    def add_tab(self, tab_id: str, text_key: str, *, first: bool = False) -> None:
        """Add a tab button after the others (or before them all when ``first``)."""
        if tab_id in self._tab_buttons:
            raise ValueError(f"the tab {tab_id!r} is already in the top bar")
        button = QPushButton(self)
        button.setProperty("tab", True)
        button.setProperty("current", False)
        button.clicked.connect(lambda _checked=False, tab=tab_id: self.tab_chosen.emit(tab))
        self._tab_buttons[tab_id] = button
        self._tab_keys[tab_id] = text_key
        self._order.insert(0 if first else len(self._order), tab_id)
        self._tab_row.insertWidget(0 if first else self._tab_row.count(), button)
        button.setText(self._catalog.t(text_key))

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
        self.agents_badge.setText(str(count))
        self.agents_badge.setToolTip(tip)
        self.agents_badge.setVisible(count > 0)

    def apply_texts(self) -> None:
        """Set the texts of the app name, the tabs, the gear and the language button."""
        self._title.setText(self._catalog.t(self._title_key))
        for tab_id, button in self._tab_buttons.items():
            button.setText(self._catalog.t(self._tab_keys[tab_id]))
        self.settings_button.setText(self._catalog.t(SETTINGS_KEY))
        self.language_button.setText(self._catalog.t(LANGUAGE_KEY))
        self.help_button.setText(self._catalog.t(HELP_KEY))
        self.help_button.setToolTip(self._catalog.t(HELP_TIP_KEY))
        self._language.apply_texts()
