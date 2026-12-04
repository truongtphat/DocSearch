"""Places the saved and recent searches panel in the main window (M5-T06).

The panel goes in a dock on the left. A "Save search" action in a toolbar asks for a name (the
search text is the default) and stores the search the controls describe now. The main window
creates this object and disposes it when it closes. Texts come from the catalog.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDockWidget, QInputDialog, QMainWindow, QToolBar

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.widgets.saved_searches_panel import SavedSearchesPanel


class SavedSearchesView(QObject):
    """Wires the panel, its dock and the Save search action to the view models."""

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
        self._dock = QDockWidget(window)
        self._dock.setObjectName("saved-searches")
        self._dock.setWidget(self._panel)
        window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._dock)
        self._save = QAction(self._catalog.t("saved.save"), self)
        self._save.triggered.connect(lambda _checked=False: self._save_current())
        self._toolbar = QToolBar(window)
        self._toolbar.addAction(self._save)
        window.addToolBar(self._toolbar)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        saved.refresh()

    def dispose(self) -> None:
        """Stop listening to the panel's view model (the window is closing)."""
        self._panel.dispose()

    def _apply_texts(self) -> None:
        self._dock.setWindowTitle(self._catalog.t("saved.title"))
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
