"""The folder pane of the search tab (M14-T09): the watched folders with check boxes, and their
subfolders read one level at a time when a folder expands.

Ticking a folder selects it for the search; only one folder is ticked at a time (the view model's
``tick`` rule), and "All folders" clears the choice. The header has a collapse button: a collapsed
pane keeps only its header. Right-clicking a watched folder renames it or resets its name. The
pane draws the view model's state and forwards the user's actions; it holds no rule.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QMenu,
    QSplitter,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from docsearch.common.errors import DocSearchError
from docsearch.domain.folder_label import same_folder
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import FOLDER_PANE, FOLDER_PANE_TOGGLE, named
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.folder_pane_vm import FolderPaneViewModel
from docsearch.gui.views.folder_pane_tree import (
    all_item,
    folder_item,
    folder_of,
    is_placeholder,
    is_watched_root,
    iter_items,
    set_check,
)
from docsearch.gui.widgets.card import Card

_LOG = logging.getLogger(__name__)
# A window narrower than this starts with the pane collapsed (first start only).
PANE_MIN_WINDOW_PX = 1440
# A collapsed pane is a slim strip: the toggle and a small margin on each side (M14-T11 fix 3).
STRIP_MARGIN_PX = 4
STRIP_WIDTH_PX = TOKENS.button_height + 2 * STRIP_MARGIN_PX
GLYPH_OPEN = "\u2039"  # single left-pointing angle quotation mark: folds the pane
GLYPH_CLOSED = "\u203a"  # single right-pointing angle quotation mark: opens the pane


def default_open(window_width: int) -> bool:
    """The pane's state on the first start: open only in a window of at least the minimum."""
    return window_width >= PANE_MIN_WINDOW_PX


class FolderPane(Card):
    """Header (title and collapse button), then the tree of folders."""

    def __init__(
        self,
        view_model: FolderPaneViewModel,
        catalog: Catalog,
        host: QWidget,
        parent: QWidget | None = None,
        *,
        is_open: bool | None = None,
        remember_open: Callable[[bool], None] | None = None,
    ) -> None:
        super().__init__("", parent)
        self.setObjectName(FOLDER_PANE)
        # Keep strong references: the view model and the window that owns the rename dialog.
        self._vm = view_model
        self._catalog = catalog
        self._host = host
        self._remember_open = remember_open
        self._decided = is_open is not None
        self._built: tuple[tuple[str, str], ...] | None = None
        self._open_max_width = self.maximumWidth()
        self._title = QLabel(self)
        self._title.setProperty("role", "title")
        self._toggle = named(QToolButton(self), FOLDER_PANE_TOGGLE)
        self._toggle.setFixedWidth(TOKENS.button_height)
        self._toggle.clicked.connect(lambda _checked=False: self._flip())
        self._tree = QTreeWidget(self)
        self._tree.setHeaderHidden(True)
        self._tree.setColumnCount(1)
        self._tree.itemChanged.connect(self._on_item_changed)
        self._tree.itemExpanded.connect(self._on_expanded)
        self._tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self._tree.customContextMenuRequested.connect(self._on_context_menu)
        self._layout_rows()
        self._is_open = True
        view_model.subscribe(self.redraw)
        catalog.subscribe(self.apply_texts)
        self.set_open(True if is_open is None else is_open)
        self.apply_texts()

    def _layout_rows(self) -> None:
        header = QHBoxLayout()
        header.addWidget(self._title)
        header.addStretch(1)
        header.addWidget(self._toggle)
        self.body().addLayout(header)
        self.body().addWidget(self._tree, 1)

    # --- state -------------------------------------------------------------------------------
    @property
    def is_open(self) -> bool:
        """True when the tree is shown; a collapsed pane keeps only its header."""
        return self._is_open

    def set_open(self, is_open: bool) -> None:
        """Show or fold the tree. A folded pane is a slim strip with only the toggle."""
        self._is_open = is_open
        self._tree.setVisible(is_open)
        self._title.setVisible(is_open)
        margin = TOKENS.padding if is_open else STRIP_MARGIN_PX
        self.body().setContentsMargins(margin, margin, margin, margin)
        self.setMaximumWidth(self._open_max_width if is_open else STRIP_WIDTH_PX)
        self._fit_splitter()
        self._toggle.setText(GLYPH_OPEN if is_open else GLYPH_CLOSED)
        self._set_toggle_tip()

    def decide_on_show(self, window_width: int) -> None:
        """The first start only: open or fold the pane by the window's width, and remember it.
        Later starts keep the remembered state."""
        if not self._decided:
            self._decided = True
            self._set_and_remember(default_open(window_width))

    def _flip(self) -> None:
        """The collapse button: fold or show the tree, and remember the state."""
        self._set_and_remember(not self._is_open)

    def _set_and_remember(self, is_open: bool) -> None:
        self.set_open(is_open)
        if self._remember_open is None:
            return
        try:
            self._remember_open(is_open)
        except DocSearchError:
            _LOG.warning("folder pane state not saved")

    # --- texts -------------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """The title, the button and the "All folders" item in the catalog's language."""
        self._title.setText(self._catalog.t("folders.title"))
        self._set_toggle_tip()
        self._built = None  # the "All folders" text is in the tree: rebuild it
        self.redraw()

    def _fit_splitter(self) -> None:
        """The splitter keeps the old width of a card that became narrow: give the room back."""
        splitter = self.parentWidget()
        if not isinstance(splitter, QSplitter):
            return
        index = splitter.indexOf(self)
        if index < 0:
            return
        sizes = splitter.sizes()
        sizes[index] = min(sizes[index], self.maximumWidth())
        splitter.setSizes(sizes)

    def _set_toggle_tip(self) -> None:
        """The toggle is a glyph: its tooltip and accessible name carry the words."""
        text = self._catalog.t(_toggle_key(self._is_open))
        self._toggle.setToolTip(text)
        self._toggle.setAccessibleName(text)

    # --- drawing -----------------------------------------------------------------------------
    def redraw(self) -> None:
        """Rebuild the tree when the watched folders or their names changed; else show the
        selection only (so an expanded folder stays expanded while the search runs)."""
        labels = tuple((str(root), self._vm.label(root).text) for root in self._vm.roots)
        if labels != self._built:
            self._build(labels)
        self._show_selection()

    def _build(self, labels: tuple[tuple[str, str], ...]) -> None:
        self._built = labels
        self._tree.blockSignals(True)
        try:
            self._tree.clear()
            self._tree.addTopLevelItem(all_item(self._catalog.t("folders.all")))
            for root in self._vm.roots:
                full = str(root)
                self._tree.addTopLevelItem(folder_item(root, self._vm.label(root).text, full))
        finally:
            self._tree.blockSignals(False)

    def _show_selection(self) -> None:
        """Tick the selected folder only; "All folders" is ticked when nothing is selected."""
        selected = self._vm.selected
        self._tree.blockSignals(True)
        try:
            for item in iter_items(self._tree):
                if is_placeholder(item):
                    continue
                set_check(item, _ticked(folder_of(item), selected))
        finally:
            self._tree.blockSignals(False)

    # --- user input --------------------------------------------------------------------------
    def _on_item_changed(self, item: QTreeWidgetItem, column: int) -> None:
        """A check box was ticked or unticked by the user: the view model decides the rest."""
        if column != 0 or is_placeholder(item):
            return
        checked = item.checkState(0) == Qt.CheckState.Checked
        self._vm.tick(folder_of(item), checked)

    def _on_expanded(self, item: QTreeWidgetItem) -> None:
        """Read the subfolders of a folder the first time it opens (one level)."""
        folder = folder_of(item)
        if folder is None or not _has_placeholder(item):
            return
        self._tree.blockSignals(True)
        try:
            item.takeChildren()
            for child in self._vm.children(folder):
                item.addChild(folder_item(child, child.name, str(child)))
        finally:
            self._tree.blockSignals(False)
        self._show_selection()

    def _on_context_menu(self, position: QPoint) -> None:
        item = self._tree.itemAt(position)
        if item is None or not is_watched_root(item):
            return
        menu = QMenu(self._tree)
        menu.addAction(self._catalog.t("folders.rename"), lambda: self._rename(item))
        menu.addAction(self._catalog.t("folders.reset_name"), lambda: self._reset(item))
        menu.exec(self._tree.viewport().mapToGlobal(position))  # the menu is modal

    def _rename(self, item: QTreeWidgetItem) -> None:
        root = folder_of(item)
        if root is None:
            return
        text, ok = QInputDialog.getText(
            self._host,
            self._catalog.t("folders.rename"),
            self._catalog.t("folders.rename_prompt"),
            text=self._vm.label(root).text,
        )
        if ok:
            self._save_name(root, text)

    def _reset(self, item: QTreeWidgetItem) -> None:
        root = folder_of(item)
        if root is not None:
            self._save_name(root, None)

    def _save_name(self, root: Path, name: str | None) -> None:
        """The view model saves the name, or keeps the old one and logs why (it never raises)."""
        self._vm.rename(root, name)

    def dispose(self) -> None:
        """Release the view model's subscription (the window is closing)."""
        self._vm.dispose()


def _toggle_key(is_open: bool) -> str:
    return "folders.collapse" if is_open else "folders.expand"


def _ticked(item_folder: Path | None, selected: Path | None) -> bool:
    """The "All folders" item (no folder) is ticked when nothing is selected; a folder when it is
    the selected one."""
    if item_folder is None or selected is None:
        return item_folder is None and selected is None
    return same_folder(item_folder, selected)


def _has_placeholder(item: QTreeWidgetItem) -> bool:
    children = (item.child(index) for index in range(item.childCount()))
    return any(child is not None and is_placeholder(child) for child in children)
