"""The saved and recent searches panel (M5-T06): two lists, a context menu and a message line.

The panel draws :class:`SavedSearchesViewModel` and forwards user actions. Double-click (or
Enter) on a row reruns it. The context menu renames or deletes it; both ask first, through a
dialog. Every visible text comes from the UI text catalog.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QFrame,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.saved_search import SavedSearch
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.saved_searches_vm import (
    SavedSearchesViewModel,
    recent_label,
    tooltip,
)

ID_ROLE = Qt.ItemDataRole.UserRole
RECENT_TAB = 0
SAVED_TAB = 1


class SavedSearchesPanel(QWidget):
    """Recent and saved searches in two tabs, with rename and delete from a context menu."""

    def __init__(
        self, vm: SavedSearchesViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._tabs = QTabWidget(self)
        self._recent_list = self._list_widget()
        self._saved_list = self._list_widget()
        self._tabs.addTab(self._recent_list, "")
        self._tabs.addTab(self._saved_list, "")
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._message.setProperty("role", "muted")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._tabs, 1)
        layout.addWidget(self._message)
        self._tabs.currentChanged.connect(lambda _index: self._redraw())
        self._unsubscribe = vm.subscribe(self._redraw)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    def dispose(self) -> None:
        """Stop listening to the view model (the window is closing)."""
        self._unsubscribe()

    # --- building --------------------------------------------------------------------------
    def _list_widget(self) -> QListWidget:
        widget = QListWidget(self)
        widget.setFrameShape(QFrame.Shape.NoFrame)
        widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        widget.customContextMenuRequested.connect(partial(self._show_menu, widget))
        widget.itemActivated.connect(self._on_activated)
        return widget

    # --- texts -----------------------------------------------------------------------------
    def _t(self, key: str) -> str:
        return self._catalog.t(key)

    def _apply_texts(self) -> None:
        self._tabs.setTabText(RECENT_TAB, self._t("saved.tab_recent"))
        self._tabs.setTabText(SAVED_TAB, self._t("saved.tab_saved"))
        self._redraw()

    # --- drawing ---------------------------------------------------------------------------
    def _redraw(self) -> None:
        self._fill(self._recent_list, self._vm.recent, self._recent_text)
        self._fill(self._saved_list, self._vm.saved, _saved_label)
        self._message.setText(self._message_text())

    def _recent_text(self, entry: SavedSearch) -> str:
        return recent_label(entry, self._catalog.t)

    def _fill(
        self,
        widget: QListWidget,
        entries: tuple[SavedSearch, ...],
        label: Callable[[SavedSearch], str],
    ) -> None:
        widget.clear()
        for entry in entries:
            item = QListWidgetItem(label(entry))
            item.setData(ID_ROLE, entry.id)
            item.setToolTip(tooltip(entry, self._catalog.t))
            widget.addItem(item)

    def _message_text(self) -> str:
        error = self._vm.error
        if error is not None:
            return self._t(error)
        if self._tabs.currentIndex() == RECENT_TAB and not self._vm.recent:
            return self._t("saved.empty_recent")
        if self._tabs.currentIndex() == SAVED_TAB and not self._vm.saved:
            return self._t("saved.empty_saved")
        return ""

    # --- user input ------------------------------------------------------------------------
    def _on_activated(self, item: QListWidgetItem) -> None:
        self._vm.rerun(_item_id(item))

    def _show_menu(self, widget: QListWidget, position: QPoint) -> None:
        """Rename (saved searches only: a recent entry is named by its query) and delete."""
        item = widget.itemAt(position)
        if item is None:
            return
        menu = QMenu(widget)
        rename: QAction | None = None
        if widget is self._saved_list:
            rename = menu.addAction(self._t("saved.rename"))
        delete = menu.addAction(self._t("saved.delete"))
        # exec returns None when the menu is dismissed; that matches neither action.
        chosen = menu.exec(widget.viewport().mapToGlobal(position))
        if rename is not None and chosen is rename:
            self.ask_rename(_item_id(item), item.text())
        elif chosen is delete:
            self.ask_delete(_item_id(item))

    def ask_rename(self, search_id: int, current: str) -> None:
        """Ask for a new name, then rename the search. Also used by the search header's menu."""
        name, ok = QInputDialog.getText(
            self,
            self._t("saved.rename_title"),
            self._t("saved.rename_label"),
            text=current,
        )
        if ok:
            self._vm.rename(search_id, name)

    def ask_delete(self, search_id: int) -> None:
        """Ask first, then delete the search. Also used by the search header's menu."""
        answer = QMessageBox.question(
            self,
            self._t("saved.delete_title"),
            self._t("saved.delete_question"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.delete(search_id)


def _item_id(item: QListWidgetItem) -> int:
    return int(item.data(ID_ROLE))


def _saved_label(entry: SavedSearch) -> str:
    return entry.name
