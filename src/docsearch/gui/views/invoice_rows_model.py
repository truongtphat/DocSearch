"""A read-only table model of text cells under fixed header keys (M13-T11): the lines and the VAT
rates of an XML invoice's detail. It only holds the text it is given and draws it; no rule lives
here. Moved out of ``invoice_table`` (M15-T36) to keep that module short.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QObject, QPersistentModelIndex, Qt

from docsearch.gui.i18n import Catalog
from docsearch.gui.views.table_marks import ALIGN_RIGHT, header_align


class RowsModel(QAbstractTableModel):
    """A read-only table of text cells under fixed header keys (the lines and rates of a detail)."""

    def __init__(
        self,
        catalog: Catalog,
        header_keys: Sequence[str],
        right_columns: frozenset[int] = frozenset(),
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._header_keys = tuple(header_keys)
        self._right = right_columns
        self._rows: tuple[tuple[str, ...], ...] = ()

    def set_rows(self, rows: Sequence[tuple[str, ...]]) -> None:
        """Show ``rows``; each row has one text per header."""
        self.beginResetModel()
        self._rows = tuple(tuple(cells) for cells in rows)
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """One line per row given."""
        if parent is not None and parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """One column per header key."""
        if parent is not None and parent.isValid():
            return 0
        return len(self._header_keys)

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        """The text of one cell; numbers are right-aligned."""
        if not index.isValid():
            return None
        if role == Qt.ItemDataRole.DisplayRole:
            return self._rows[index.row()][index.column()]
        if role == Qt.ItemDataRole.TextAlignmentRole and index.column() in self._right:
            return ALIGN_RIGHT
        return None

    def headerData(  # noqa: N802 - Qt name
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        """The column titles, from the catalog; a number's title sits on the right."""
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return header_align(section in self._right)
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        return self._catalog.t(self._header_keys[section])

    def refresh_texts(self) -> None:
        """Tell the view that the titles changed (a language change)."""
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(self._header_keys) - 1)
