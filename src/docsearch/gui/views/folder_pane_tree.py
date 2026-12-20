"""Tree items of the folder pane (M14-T09): the "All folders" item, the watched folders and their
subfolders. Qt items only; what is selected and what is listed comes from the view model.

An item keeps its folder's path text in ``FOLDER_ROLE``. The "All folders" item keeps no path; a
placeholder child (kept in ``PLACEHOLDER_ROLE``) lets a folder show its expand arrow before its
subfolders are read.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

FOLDER_ROLE = Qt.ItemDataRole.UserRole
PLACEHOLDER_ROLE = Qt.ItemDataRole.UserRole + 1
_CHECKABLE = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsUserCheckable


def _check_flags(item: QTreeWidgetItem) -> None:
    item.setFlags(_CHECKABLE)
    item.setCheckState(0, Qt.CheckState.Unchecked)


def all_item(text: str) -> QTreeWidgetItem:
    """The top item: no folder, so it has no path (``folder_of`` gives ``None``)."""
    item = QTreeWidgetItem([text])
    _check_flags(item)
    return item


def folder_item(folder: Path, text: str, full: str) -> QTreeWidgetItem:
    """A folder row; ``text`` is its label, ``full`` its tooltip (the full path)."""
    item = QTreeWidgetItem([text])
    _check_flags(item)
    item.setData(0, FOLDER_ROLE, str(folder))
    item.setToolTip(0, full)
    item.addChild(placeholder_item())
    return item


def placeholder_item() -> QTreeWidgetItem:
    """A child that stands for the subfolders not read yet; it is replaced on expand."""
    item = QTreeWidgetItem([""])
    item.setData(0, PLACEHOLDER_ROLE, True)
    item.setFlags(Qt.ItemFlag.NoItemFlags)
    return item


def is_placeholder(item: QTreeWidgetItem) -> bool:
    return bool(item.data(0, PLACEHOLDER_ROLE))


def folder_of(item: QTreeWidgetItem) -> Path | None:
    """The folder an item stands for; ``None`` for the "All folders" item."""
    text = item.data(0, FOLDER_ROLE)
    return None if not text else Path(str(text))


def is_watched_root(item: QTreeWidgetItem) -> bool:
    """A top-level folder item: one of the watched folders (not "All folders")."""
    return item.parent() is None and folder_of(item) is not None


def iter_items(tree: QTreeWidget) -> Iterator[QTreeWidgetItem]:
    """Every item of the tree, the ones under collapsed folders too."""
    stack = [tree.topLevelItem(index) for index in range(tree.topLevelItemCount())]
    while stack:
        item = stack.pop()
        if item is None:
            continue
        yield item
        stack.extend(item.child(index) for index in range(item.childCount()))


def set_check(item: QTreeWidgetItem, checked: bool) -> None:
    item.setCheckState(0, Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked)
