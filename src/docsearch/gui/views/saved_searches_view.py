"""Wires the saved and recent searches to the view models (M5-T06, a page part since M8-T04).

The history menu (▾ beside the search box, :class:`HistoryMenu`) lists them; the search page
shows :attr:`SavedSearchesView.save_action` in its results menu. A "Save search" action asks for
a name (the search text is the default) and stores the search the controls describe now. Rename
and delete ask first, in a dialog. When a save, rename, delete or rerun the user asked for fails,
the error is shown once, in a message box. The search page creates this object and disposes it
when the window closes. Texts come from the catalog.
"""

from __future__ import annotations

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QInputDialog, QMainWindow, QMessageBox

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import ACTION_SAVE_SEARCH
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel


class SavedSearchesView(QObject):
    """Wires the menu's dialogs and the Save search action to the view models."""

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
        self._save = QAction(self._catalog.t("saved.save"), self)
        self._save.setObjectName(ACTION_SAVE_SEARCH)
        self._save.triggered.connect(lambda _checked=False: self._save_current())
        self._unsubscribe = saved.subscribe(self._on_changed)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        saved.refresh()

    @property
    def save_action(self) -> QAction:
        """The "Save search" action; the search page shows it in its results menu."""
        return self._save

    def ask_rename(self, search_id: int, current: str) -> None:
        """Ask for a new name, then rename the search. Used by the history menu."""
        name, ok = QInputDialog.getText(
            self._window,
            self._catalog.t("saved.rename_title"),
            self._catalog.t("saved.rename_label"),
            text=current,
        )
        if ok:
            self._saved.rename(search_id, name)

    def ask_delete(self, search_id: int) -> None:
        """Ask first, then delete the search. Used by the history menu."""
        answer = QMessageBox.question(
            self._window,
            self._catalog.t("saved.delete_title"),
            self._catalog.t("saved.delete_question"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._saved.delete(search_id)

    def dispose(self) -> None:
        """Stop listening to the view model (the window is closing)."""
        self._unsubscribe()

    def _apply_texts(self) -> None:
        self._save.setText(self._catalog.t("saved.save"))

    def _on_changed(self) -> None:
        """A save, rename, delete or rerun the user asked for failed: say so once, in a box."""
        failure = self._saved.take_failure()
        if failure is not None:
            QMessageBox.warning(
                self._window, self._catalog.t("app.title"), self._catalog.t(failure)
            )

    def _save_current(self) -> None:
        name, ok = QInputDialog.getText(
            self._window,
            self._catalog.t("saved.save_title"),
            self._catalog.t("saved.save_label"),
            text=self._search.query.strip(),
        )
        if ok:
            self._saved.save_current(name)
