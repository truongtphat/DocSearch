"""The plain table look (M14-T13): no grid, a thin line under each row, rows at least 32 px high
and never shorter than their text needs. The colours and the row line are painted by the
``plain`` rules of the theme (``theme/stylesheet_tables.py``); this module only sets the property
and the sizes. Used by the Invoices tab list and by its detail tables.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QAbstractItemModel
from PySide6.QtWidgets import QHeaderView, QTableView

from docsearch.gui.widgets.polish import set_properties

PLAIN_PROPERTY: Final = "plain"
ROW_MIN_HEIGHT_PX: Final = 32


def apply_plain_table(view: QTableView) -> None:
    """Give ``view`` the plain look: no grid, the ``plain`` property, rows at least 32 px high.

    Rows size to their contents above that minimum, so a larger font never cuts a row short.
    """
    view.setShowGrid(False)
    set_properties(view, {PLAIN_PROPERTY: "true"})
    vertical = view.verticalHeader()
    vertical.setMinimumSectionSize(ROW_MIN_HEIGHT_PX)
    vertical.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)


def fit_height(view: QTableView, *, max_rows: int | None = None) -> None:
    """Make ``view`` as tall as its rows (at most ``max_rows``), so it shows no inner scroll bar.

    A table inside a scrolling page must not scroll by itself: a second scroll area traps the wheel.
    """
    model: QAbstractItemModel | None = view.model()
    if model is None:
        return
    rows = model.rowCount()
    if max_rows is not None:
        rows = min(rows, max_rows)
    body = sum(_row_height(view, row) for row in range(rows))
    header = view.horizontalHeader().sizeHint().height()
    view.setFixedHeight(header + body + 2 * view.frameWidth())


def _row_height(view: QTableView, row: int) -> int:
    """The height a row needs: its text, the header's section sizes, and its button widgets."""
    vertical = view.verticalHeader()
    columns = range(view.model().columnCount())
    widgets = [_widget_height(view, row, column) for column in columns]
    return max(
        view.sizeHintForRow(row),
        vertical.minimumSectionSize(),
        vertical.defaultSectionSize(),
        *widgets,
    )


def _widget_height(view: QTableView, row: int, column: int) -> int:
    widget = view.indexWidget(view.model().index(row, column))
    return 0 if widget is None else widget.sizeHint().height()
