"""The Language menu shared by the desktop windows (M5-T02, moved here in M5-T03).

One checkable action per language in the catalog. Choosing one switches the catalog's language;
the menu and its title follow the catalog's language.
"""

from __future__ import annotations

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu

from docsearch.gui.i18n import Catalog

MENU_KEY = "menu.language"


class LanguageMenu:
    """Fills ``menu`` with one entry per language and keeps the texts and checks up to date."""

    def __init__(self, menu: QMenu, catalog: Catalog) -> None:
        self._menu = menu
        self._catalog = catalog
        self._actions: dict[str, QAction] = {}
        for code, name in catalog.available():
            action = QAction(name, menu)
            action.setCheckable(True)
            action.triggered.connect(lambda _checked=False, code=code: catalog.set_language(code))
            menu.addAction(action)
            self._actions[code] = action
        self.apply_texts()

    def apply_texts(self) -> None:
        """Set the menu title and check the entry of the language in use."""
        self._menu.setTitle(self._catalog.t(MENU_KEY))
        current = self._catalog.language
        for code, action in self._actions.items():
            action.setChecked(code == current)
