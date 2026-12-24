"""The list of the Contracts screen (M15-T23): the table of one page, and the totals text.

The model holds only the rows the view model gave it and draws them. A value that is not settled
yet is marked with the same `` ?`` as the ``contracts`` command, and its tooltip says why. A zero
"to check" or zero copies stays empty. Every title and tooltip comes from the catalog, read when it
is drawn, so a language change shows at once after :meth:`ContractListModel.refresh_texts`.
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
    Signal,
)
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import CONTRACT_TABLE, named
from docsearch.gui.viewmodels.contract_views import (
    NONE_KEY,
    ContractRowView,
    ContractTotalsView,
)
from docsearch.gui.views.invoice_table import ALIGN_RIGHT, header_align
from docsearch.gui.widgets.plain_table import apply_plain_table

UNSETTLED_MARK: Final = " ?"  # the mark of the ``contracts`` command for a value not settled yet
LIST_COLUMN_KEYS: Final = (
    "contracts.col_signed",
    "contracts.col_number",
    "contracts.col_parties",
    "contracts.col_value",
    "contracts.col_currency",
    "contracts.col_ends",
    "contracts.col_to_check",
    "contracts.col_copies",
)
VALUE_COLUMN: Final = 3
CURRENCY_COLUMN: Final = 4
ENDS_COLUMN: Final = 5
TO_CHECK_COLUMN: Final = 6
COPIES_COLUMN: Final = 7
RIGHT_COLUMNS: Final = frozenset({VALUE_COLUMN, TO_CHECK_COLUMN, COPIES_COLUMN})
# The columns the detail pane shows in full; hidden while the page pane sits beside the list.
DETAIL_ONLY_COLUMNS: Final = frozenset({CURRENCY_COLUMN, ENDS_COLUMN, COPIES_COLUMN})
# The parties take the spare width; the other columns fit their text.
STRETCH_COLUMN: Final = 2


def totals_text(catalog: Catalog, totals: Sequence[ContractTotalsView]) -> str:
    """One line per currency: the contracts, the settled total and the values to check; then one
    line that says copies count once, when any copy was left out of the totals."""
    lines = [
        catalog.t(
            "contracts.totals",
            currency=row.currency,
            count=row.count,
            total=row.total_text,
            to_check=row.to_check,
        )
        for row in totals
    ]
    if any(row.copies for row in totals):
        lines.append(catalog.t("contracts.copies_once"))
    return "\n".join(lines)


def _value_cell(row: ContractRowView, none_text: str) -> str:
    """The value as text; a value that is not settled yet gets the mark, unless there is none."""
    if row.value_settled or row.value_text == none_text:
        return row.value_text
    return row.value_text + UNSETTLED_MARK


def _cell(row: ContractRowView, column: int, none_text: str) -> str:
    cells = (
        row.date_text,
        row.number_text,
        ", ".join(row.parties),
        _value_cell(row, none_text),
        row.currency or "",
        row.end_date_text,
        str(row.to_check) if row.to_check else "",
        str(row.copies) if row.copies else "",
    )
    return cells[column]


class ContractListModel(QAbstractTableModel):
    """The rows of one page of the contracts list; read-only, sorted by the view model."""

    def __init__(self, catalog: Catalog, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._rows: tuple[ContractRowView, ...] = ()

    def set_rows(self, rows: Sequence[ContractRowView]) -> None:
        """Show ``rows`` instead of the rows before; the same rows change nothing."""
        new_rows = tuple(rows)
        if new_rows == self._rows:
            return
        self.beginResetModel()
        self._rows = new_rows
        self.endResetModel()

    def row_at(self, row: int) -> ContractRowView:
        """The row shown at position ``row``."""
        return self._rows[row]

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """One line per contract of the page."""
        if parent is not None and parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """The eight columns of the list."""
        if parent is not None and parent.isValid():
            return 0
        return len(LIST_COLUMN_KEYS)

    def data(
        self, index: QModelIndex | QPersistentModelIndex, role: int = Qt.ItemDataRole.DisplayRole
    ) -> Any:
        """The text, tooltip or alignment of one cell."""
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return _cell(row, column, self._catalog.t(NONE_KEY))
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._tooltip(row, column)
        if role == Qt.ItemDataRole.TextAlignmentRole and column in RIGHT_COLUMNS:
            return ALIGN_RIGHT
        return None

    def headerData(  # noqa: N802 - Qt name
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        """The column titles, from the catalog; the numbers' titles sit on the right."""
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return header_align(section in RIGHT_COLUMNS)
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        return self._catalog.t(LIST_COLUMN_KEYS[section])

    def refresh_texts(self) -> None:
        """Tell the view that the titles and tooltips changed (a language change)."""
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(LIST_COLUMN_KEYS) - 1)
        if self._rows:
            last = self.index(len(self._rows) - 1, len(LIST_COLUMN_KEYS) - 1)
            self.dataChanged.emit(self.index(0, 0), last)

    def _none(self) -> str:
        return self._catalog.t(NONE_KEY)

    def _tooltip(self, row: ContractRowView, column: int) -> str | None:
        if column == VALUE_COLUMN and not row.value_settled and row.value_text != self._none():
            return self._catalog.t("contracts.unsettled_tip")
        if column == TO_CHECK_COLUMN and row.to_check:
            return self._catalog.t("contracts.to_check_tip", count=row.to_check)
        return None


class ContractTableView(QTableView):
    """The contracts list: single selection, no editing, no header sort; Esc is reported."""

    escape_pressed = Signal()

    def __init__(self, model: ContractListModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        named(self, CONTRACT_TABLE)
        self.setModel(model)
        apply_plain_table(self)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setWordWrap(False)
        self.verticalHeader().setVisible(False)
        header = self.horizontalHeader()
        header.setSectionsClickable(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(STRETCH_COLUMN, QHeaderView.ResizeMode.Stretch)

    def fit_beside_pane(self, beside: bool) -> None:
        """With the page pane beside the list, hide the columns the detail shows, so the parties
        keep their width; show them again when the pane closes."""
        for column in DETAIL_ONLY_COLUMNS:
            self.setColumnHidden(column, beside)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """Esc asks the page to clear the selection; every other key is the table's own."""
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)
