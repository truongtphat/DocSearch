"""Tables of the Invoices tab (M13-T11): the list of one page, a small text table for the detail,
and the totals text. The models only hold what the view model gave them and draw it; no rule lives
here.

A flagged row's badge is painted in the theme's danger colour (a token from ``theme.TOKENS``).
Every header and tooltip comes from the catalog, read when it is drawn, so a language change shows
at once after :meth:`InvoiceListModel.refresh_texts`.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Final

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QPoint,
    Qt,
    Signal,
)
from PySide6.QtGui import QBrush, QColor, QContextMenuEvent, QKeyEvent
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTableView, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.invoice_views import InvoiceRowView, TotalsRow
from docsearch.gui.widgets.plain_table import apply_plain_table

LIST_COLUMN_KEYS: Final = (
    "invoices.col_date",
    "invoices.col_number",
    "invoices.col_seller",
    "invoices.col_buyer",
    "invoices.col_total",
    "invoices.col_currency",
    "invoices.col_flags",
    "invoices.col_pdf",
)
DATE_COLUMN: Final = 0
TOTAL_COLUMN: Final = 4
FLAGS_COLUMN: Final = 6
PDF_COLUMN: Final = 7
# The seller and buyer names take the spare width; the other columns fit their text.
STRETCH_COLUMNS: Final = (2, 3)
PDF_MARK: Final = "✓"  # check mark: a linked PDF
ALIGN_RIGHT: Final = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
ALIGN_LEFT: Final = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def header_align(right: bool) -> int:
    """A header sits over its column: right over a number, left over text."""
    return ALIGN_RIGHT if right else ALIGN_LEFT


def totals_text(catalog: Catalog, totals: Sequence[TotalsRow]) -> str:
    """One line per currency: the count, the subtotal, the VAT and the total of its invoices."""
    return "\n".join(
        catalog.t(
            "invoices.totals",
            currency=row.currency,
            count=row.count,
            subtotal=row.subtotal_text,
            vat=row.vat_text,
            total=row.total_text,
        )
        for row in totals
    )


def _cell(row: InvoiceRowView, column: int) -> str:
    cells = (
        row.date_text,
        row.number_text,
        row.seller,
        row.buyer,
        row.total_text,
        row.currency,
        row.flag_badge,
        PDF_MARK if row.has_pdf else "",
    )
    return cells[column]


class InvoiceListModel(QAbstractTableModel):
    """The rows of one page of the list; read-only, sorted by the view model."""

    def __init__(self, catalog: Catalog, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._rows: tuple[InvoiceRowView, ...] = ()

    def set_rows(self, rows: Sequence[InvoiceRowView]) -> None:
        """Show ``rows`` instead of the rows before; the same rows change nothing."""
        new_rows = tuple(rows)
        if new_rows == self._rows:
            return
        self.beginResetModel()
        self._rows = new_rows
        self.endResetModel()

    def row_at(self, row: int) -> InvoiceRowView:
        """The row shown at position ``row``."""
        return self._rows[row]

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:  # noqa: N802 - Qt name
        """One line per invoice of the page."""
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
        """The text, tooltip, alignment or colour of one cell."""
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        column = index.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return _cell(row, column)
        if role == Qt.ItemDataRole.ToolTipRole:
            return self._tooltip(row, column)
        if role == Qt.ItemDataRole.TextAlignmentRole and column == TOTAL_COLUMN:
            return ALIGN_RIGHT
        if role == Qt.ItemDataRole.ForegroundRole and column == FLAGS_COLUMN and row.flag_count:
            return QBrush(QColor(TOKENS.danger))
        return None

    def headerData(  # noqa: N802 - Qt name
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        """The column titles, from the catalog; the total's title sits on the right."""
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.TextAlignmentRole:
            return header_align(section == TOTAL_COLUMN)
        if role != Qt.ItemDataRole.DisplayRole:
            return None
        return self._catalog.t(LIST_COLUMN_KEYS[section])

    def refresh_texts(self) -> None:
        """Tell the view that the titles and tooltips changed (a language change)."""
        self.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(LIST_COLUMN_KEYS) - 1)
        if self._rows:
            last = self.index(len(self._rows) - 1, len(LIST_COLUMN_KEYS) - 1)
            self.dataChanged.emit(self.index(0, 0), last)

    def _tooltip(self, row: InvoiceRowView, column: int) -> str | None:
        if column == FLAGS_COLUMN and row.flag_count:
            return self._catalog.t("invoices.flags_tip", count=row.flag_count)
        if column == PDF_COLUMN:
            return self._catalog.t("invoices.pdf_yes" if row.has_pdf else "invoices.pdf_no")
        return None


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


class InvoiceTableView(QTableView):
    """The list: single selection, no editing, no header sort; Esc and the menu are reported."""

    escape_pressed = Signal()
    context_requested = Signal(QPoint)

    def __init__(self, model: InvoiceListModel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("InvoiceTable")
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
        for column in STRETCH_COLUMNS:
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Stretch)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """Esc asks the page to clear the selection; every other key is the table's own."""
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt name
        """The page builds the menu; the table only says where it was asked."""
        self.context_requested.emit(event.globalPos())
