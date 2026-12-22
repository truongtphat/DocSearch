"""The table of the Log tab (M13-T22): one line per shown entry, warnings and errors coloured.

The model only holds the rows the view model gave it and draws them. A warning or error line is
painted in the theme's warning or danger colour (tokens from ``theme.TOKENS``). Headers come from
the catalog, read when drawn, so a language change needs only :meth:`LogTableModel.refresh_texts`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
)
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QAbstractItemView, QFrame, QHeaderView, QTableView, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.log_rows import LogRow
from docsearch.gui.widgets.plain_table import apply_plain_table

HEADER_KEYS: Final = ("log.col_time", "log.col_program", "log.col_level", "log.col_message")
MESSAGE_COLUMN: Final = 3


def _colour_of(row: LogRow) -> str | None:
    """The theme colour of a line, or None for an ordinary line."""
    if row.severity == "error":
        return TOKENS.danger
    if row.severity == "warning":
        return TOKENS.warning
    return None


class LogTableModel(QAbstractTableModel):
    """The shown entries, oldest first; read-only."""

    def __init__(self, catalog: Catalog, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._rows: tuple[LogRow, ...] = ()

    def set_rows(self, rows: Sequence[LogRow]) -> None:
        """Show ``rows`` instead of the rows before; the same rows change nothing."""
        new_rows = tuple(rows)
        if new_rows == self._rows:
            return
        self.beginResetModel()
        self._rows = new_rows
        self.endResetModel()

    def row_at(self, row: int) -> LogRow:
        """The line shown at position ``row``."""
        return self._rows[row]

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """One line per shown entry."""
        if parent is not None and parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """Time, program, level and message."""
        if parent is not None and parent.isValid():
            return 0
        return len(HEADER_KEYS)

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        """The text of a cell, or the colour of a warning or error line."""
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return _cell(row, index.column())
        colour = _colour_of(row)
        if role == Qt.ItemDataRole.ForegroundRole and colour is not None:
            return QBrush(QColor(colour))
        return None

    def headerData(  # noqa: N802 - Qt name
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        """The column titles, from the catalog."""
        if orientation != Qt.Orientation.Horizontal or role != Qt.ItemDataRole.DisplayRole:
            return None
        return self._catalog.t(HEADER_KEYS[section])

    def refresh_texts(self) -> None:
        """Tell the view that the titles changed (a language change)."""
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(HEADER_KEYS) - 1)


def _cell(row: LogRow, column: int) -> str:
    cells = (row.time, row.program, row.level, row.message)
    return cells[column]


class LogTableView(QTableView):
    """The lines: one selected line at a time, no editing; the message column takes the width."""

    def __init__(self, model: LogTableModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("LogTable")
        self.setModel(model)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setWordWrap(False)
        apply_plain_table(self)  # the plain look: horizontal lines in the border colour (M14-T20)
        self.verticalHeader().setVisible(False)
        header = self.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(MESSAGE_COLUMN, QHeaderView.ResizeMode.Stretch)
