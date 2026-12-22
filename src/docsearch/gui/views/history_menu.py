"""The ▾ history menu beside the search box (M14-T26): the last error, every stored recent search
(one click runs it; a submenu deletes one), and the saved searches, each a submenu with run,
rename and delete.

The menu is filled each time it is about to show, from the saved-search view model, so it always
draws the state at that moment. Rename and delete go through the saved searches view's dialogs.
Texts are escaped (``&`` is shown, not taken as a shortcut). Every visible text comes from the
catalog.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtWidgets import QMenu, QWidget

from docsearch.domain.saved_search import SavedSearch
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import SavedSearchesViewModel, recent_label, tooltip
from docsearch.gui.views.saved_searches_view import SavedSearchesView


class HistoryMenu(QMenu):
    """Recent and saved searches: run, delete a recent one, rename or delete a saved one."""

    def __init__(
        self,
        saved: SavedSearchesViewModel,
        catalog: Catalog,
        dialogs: SavedSearchesView | None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._saved = saved
        self._catalog = catalog
        self._dialogs = dialogs
        self.setToolTipsVisible(True)
        self.aboutToShow.connect(self._fill)

    def _fill(self) -> None:
        """Rebuild the menu from the view model's state: error, recent, saved."""
        self.clear()
        translate = self._catalog.t
        if self._saved.error is not None:
            _disabled_line(self, translate(self._saved.error))
        self.addSection(translate("saved.tab_recent"))
        recent = self._saved.recent
        if not recent:
            _disabled_line(self, translate("saved.empty_recent"))
        for entry in recent:
            self._add_run(self, entry, recent_label(entry, translate))
        self._add_delete_recent(recent)
        self.addSection(translate("saved.tab_saved"))
        if not self._saved.saved:
            _disabled_line(self, translate("saved.empty_saved"))
        for entry in self._saved.saved:
            self._add_saved(entry)

    def _add_run(self, menu: QMenu, entry: SavedSearch, label: str) -> None:
        action = menu.addAction(_escaped(label))
        action.setToolTip(tooltip(entry, self._catalog.t))
        action.triggered.connect(lambda _checked=False, i=entry.id: self._saved.rerun(i))

    def _add_delete_recent(self, recent: Sequence[SavedSearch]) -> None:
        """A submenu under the recent entries that deletes one of them; none when there are none."""
        if not recent:
            return
        translate = self._catalog.t
        submenu = self.addMenu(translate("saved.delete_recent"))
        submenu.setToolTipsVisible(True)
        for entry in recent:
            action = submenu.addAction(_escaped(recent_label(entry, translate)))
            action.setToolTip(tooltip(entry, translate))
            action.triggered.connect(lambda _checked=False, i=entry.id: self._ask_delete(i))

    def _add_saved(self, entry: SavedSearch) -> None:
        """A saved search is a submenu: run it, rename it or delete it."""
        translate = self._catalog.t
        submenu = self.addMenu(_escaped(entry.name))
        submenu.menuAction().setToolTip(tooltip(entry, translate))
        self._add_run(submenu, entry, translate("search.rerun"))
        rename = submenu.addAction(translate("saved.rename"))
        rename.triggered.connect(lambda _checked=False, e=entry: self._ask_rename(e))
        delete = submenu.addAction(translate("saved.delete"))
        delete.triggered.connect(lambda _checked=False, i=entry.id: self._ask_delete(i))

    def _ask_rename(self, entry: SavedSearch) -> None:
        if self._dialogs is not None:
            self._dialogs.ask_rename(entry.id, entry.name)

    def _ask_delete(self, search_id: int) -> None:
        if self._dialogs is not None:
            self._dialogs.ask_delete(search_id)


def _escaped(text: str) -> str:
    """A menu text as shown: a single ``&`` would make the next letter a shortcut."""
    return text.replace("&", "&&")


def _disabled_line(menu: QMenu, text: str) -> None:
    action = menu.addAction(_escaped(text))
    action.setEnabled(False)
