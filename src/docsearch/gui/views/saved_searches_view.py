"""Wires the saved and recent searches panel to the view models (M5-T06, a page part since M8-T04).

The search page puts :attr:`SavedSearchesView.panel` on the left of its results and shows
:attr:`SavedSearchesView.save_action` in its filter row. A "Save search" action asks for a name
(the search text is the default) and stores the search the controls describe now. The search page
creates this object and disposes it when the window closes. Texts come from the catalog.
"""

from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QInputDialog, QMainWindow

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import ACTION_SAVE_SEARCH
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.widgets.saved_searches_panel import SavedSearchesPanel


class SavedSearchesView(QObject):
    """Wires the panel and the Save search action to the view models."""

    def __init__(
        self,
        window: QMainWindow,
        saved: SavedSearchesViewModel,
        search: SearchViewModel,
        catalog: Catalog,
    ) -> None:
        super().__init__(window)
        self._window = window
        self._saved = saved
        self._search = search
        self._catalog = catalog
        self._panel = SavedSearchesPanel(saved, catalog)
        self._save = QAction(self._catalog.t("saved.save"), self)
        self._save.setObjectName(ACTION_SAVE_SEARCH)
        self._save.triggered.connect(lambda _checked=False: self._save_current())
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        saved.refresh()

    @property
    def panel(self) -> SavedSearchesPanel:
        """The saved and recent searches list; the search page places it."""
        return self._panel

    @property
    def save_action(self) -> QAction:
        """The "Save search" action; the search page shows it as a button."""
        return self._save

    def ask_rename(self, search_id: int, current: str) -> None:
        """Rename dialog of a stored search (the panel's own; the header's menu uses it too)."""
        self._panel.ask_rename(search_id, current)

    def ask_delete(self, search_id: int) -> None:
        """Delete dialog of a stored search (the panel's own; the header's menu uses it too)."""
        self._panel.ask_delete(search_id)

    def dispose(self) -> None:
        """Stop listening to the panel's view model (the window is closing)."""
        self._panel.dispose()

    def _apply_texts(self) -> None:
        self._save.setText(self._catalog.t("saved.save"))

    def _save_current(self) -> None:
        name, ok = QInputDialog.getText(
            self._window,
            self._catalog.t("saved.save_title"),
            self._catalog.t("saved.save_label"),
            text=self._search.query.strip(),
        )
        if ok:
            self._saved.save_current(name)
