"""The problem list (M5-T07; in the Overview since M14-T15): one page of unread files.

The table holds only the page the view model gives it. Each row with a file (see
``Problem.retryable``) gets a Retry button; "Retry all" re-queues every such file. When the view
model can select files in Explorer, each row also gets an "Open folder" button, and a file that
has moved shows its message under the table. The table is exactly as tall as its rows (at most
``MAX_VISIBLE_ROWS``), so it never adds a second scroll bar to the page.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    Qt,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.status import Problem
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import PROBLEM_OPEN_FOLDER, PROBLEM_RETRY, PROBLEM_RETRY_ALL, named
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.plain_table import apply_plain_table, fit_height

COLUMNS = 4  # reason, path, retry, open folder
PATH_COLUMN = 1
ACTION_COLUMN = 2
OPEN_COLUMN = 3
HEADER_KEYS = (
    "problems.col_reason",
    "problems.col_path",
    "problems.col_action",
    "problems.col_folder",
)
MAX_VISIBLE_ROWS = 10
ROW_BUTTON_MARGIN_PX = 14  # the cell padding above and below a row's button, and the row line
COLUMN_BUTTON_MARGIN_PX = 18  # the cell padding left and right of it


# A long path is cut in its cell, so the tooltip carries the same text in full.
TEXT_ROLES = (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole)


class ProblemTableModel(QAbstractTableModel):
    """Rows of the current page: the plain reason and the path of each problem."""

    def __init__(self, catalog: Catalog, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._rows: tuple[Problem, ...] = ()

    def set_rows(self, rows: Sequence[Problem]) -> None:
        """Replace the rows of the page."""
        self.beginResetModel()
        self._rows = tuple(rows)
        self.endResetModel()

    def problem_at(self, row: int) -> Problem:
        """The problem shown in ``row``."""
        return self._rows[row]

    def rowCount(  # noqa: N802 - Qt name
        self, parent: QModelIndex | QPersistentModelIndex | None = None
    ) -> int:
        """One row per problem on the page."""
        if parent is not None and parent.isValid():
            return 0
        return len(self._rows)

    def columnCount(  # noqa: N802 - Qt name
        self, parent: QModelIndex | QPersistentModelIndex | None = None
    ) -> int:
        """Reason, path, and the two action columns."""
        if parent is not None and parent.isValid():
            return 0
        return COLUMNS

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        """The text of a reason or path cell, also as its tooltip; the others hold buttons."""
        if not index.isValid() or role not in TEXT_ROLES:
            return None
        problem = self._rows[index.row()]
        if index.column() == 0:
            return self._catalog.t(f"failure.{problem.reason}")
        if index.column() == 1:
            return str(problem.path)
        return None

    def headerData(  # noqa: N802 - Qt name
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> object:
        """Column titles from the catalog."""
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self._catalog.t(HEADER_KEYS[section])
        return None


class ProblemListWidget(QWidget):
    """Page navigation, the table, Retry per row, Open folder per row and Retry all."""

    def __init__(
        self,
        problems: ProblemsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        framed: bool = True,
    ) -> None:
        """``framed=False`` drops the border and the margins, for a list inside another card."""
        super().__init__(parent)
        self._problems = problems
        self._catalog = catalog
        self._error_key: str | None = None
        self._model = ProblemTableModel(catalog, self)
        self._table = self._build_table()
        self._empty = QLabel(self)
        self._error = QLabel(self)
        self._error.setProperty("role", "error")
        self._error.setWordWrap(True)
        self._page_label = QLabel(self)
        self._previous = QPushButton(self)
        self._previous.clicked.connect(problems.previous_page)
        self._next = QPushButton(self)
        self._next.clicked.connect(problems.next_page)
        self._retry_all = named(QPushButton(self), PROBLEM_RETRY_ALL)
        self._retry_all.setProperty("primary", True)
        self._retry_all.clicked.connect(problems.retry_all)
        self._unsubscribe = problems.subscribe(self._redraw)
        catalog.subscribe(self._apply_texts)
        card = Card("", self)
        if not framed:
            card.setProperty("card", False)
            card.body().setContentsMargins(0, 0, 0, 0)
        card.body().addWidget(self._empty)
        card.body().addWidget(self._table)
        card.body().addWidget(self._error)
        bar = QHBoxLayout()
        for widget in (self._previous, self._page_label, self._next):
            bar.addWidget(widget)
        bar.addStretch(1)
        bar.addWidget(self._retry_all)
        card.body().addLayout(bar)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(card)
        self._apply_texts()
        self._redraw()

    def _build_table(self) -> QTableView:
        """The plain table: the path takes the free width, the buttons keep theirs."""
        table = QTableView(self)
        table.setModel(self._model)
        table.setFrameShape(QFrame.Shape.NoFrame)
        table.setAlternatingRowColors(False)
        table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        table.verticalHeader().setVisible(False)
        table.setWordWrap(False)  # one line per file
        table.setTextElideMode(Qt.TextElideMode.ElideLeft)  # the file name stays readable
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(PATH_COLUMN, QHeaderView.ResizeMode.Stretch)
        for column in (ACTION_COLUMN, OPEN_COLUMN):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
        apply_plain_table(table)
        table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        return table

    @property
    def row_count(self) -> int:
        """Rows shown now (at most one page)."""
        return self._model.rowCount()

    def retry_buttons(self) -> list[QPushButton]:
        """The Retry buttons of the rows shown now, in row order."""
        return self._buttons_in(ACTION_COLUMN)

    def open_buttons(self) -> list[QPushButton]:
        """The Open folder buttons of the rows shown now, in row order."""
        return self._buttons_in(OPEN_COLUMN)

    def error_text(self) -> str:
        """The message of the last failed open, or "" when there is none."""
        return self._error.text()

    def refresh(self) -> None:
        """Read the page again through the view model."""
        self._problems.refresh()

    def dispose(self) -> None:
        """Stop listening to the view model."""
        self._unsubscribe()

    def _buttons_in(self, column: int) -> list[QPushButton]:
        buttons: list[QPushButton] = []
        for row in range(self._model.rowCount()):
            widget = self._table.indexWidget(self._model.index(row, column))
            if isinstance(widget, QPushButton):
                buttons.append(widget)
        return buttons

    def _redraw(self) -> None:
        page = self._problems.current
        self._model.set_rows(page.rows)
        for row, problem in enumerate(page.rows):
            self._add_row_buttons(row, problem)
        self._page_label.setText(
            self._catalog.t("problems.page", page=page.page + 1, pages=page.page_count)
        )
        self._previous.setEnabled(page.page > 0)
        self._next.setEnabled(page.page + 1 < page.page_count)
        self._retry_all.setEnabled(page.total > 0)
        self._empty.setText("" if page.total > 0 else self._catalog.t("problems.none"))
        self._empty.setVisible(page.total == 0)
        self._table.setVisible(page.total > 0)
        self._fit_buttons()
        fit_height(self._table, max_rows=MAX_VISIBLE_ROWS)

    def _fit_buttons(self) -> None:
        """Rows and columns large enough for their buttons, so no button is cut or covers a row."""
        header = self._table.horizontalHeader()
        heights: list[int] = []
        for column in (ACTION_COLUMN, OPEN_COLUMN):
            sizes = [button.sizeHint() for button in self._buttons_in(column)]
            heights += [size.height() for size in sizes]
            widest = max((size.width() + COLUMN_BUTTON_MARGIN_PX for size in sizes), default=0)
            self._table.setColumnWidth(column, max(widest, header.sectionSizeHint(column)))
        if heights:
            vertical = self._table.verticalHeader()
            vertical.setDefaultSectionSize(max(heights) + ROW_BUTTON_MARGIN_PX)

    def _add_row_buttons(self, row: int, problem: Problem) -> None:
        if problem.retryable and problem.file_id is not None:
            button = named(
                QPushButton(self._catalog.t("problems.retry"), self._table), PROBLEM_RETRY
            )
            button.clicked.connect(partial(self._problems.retry, problem.file_id))
            self._table.setIndexWidget(self._model.index(row, ACTION_COLUMN), button)
        if self._problems.can_open_folder:
            opener = named(
                QPushButton(self._catalog.t("problems.open_folder"), self._table),
                PROBLEM_OPEN_FOLDER,
            )
            opener.clicked.connect(partial(self._open, problem.path))
            self._table.setIndexWidget(self._model.index(row, OPEN_COLUMN), opener)

    def _open(self, path: Path) -> None:
        self._problems.open_in_folder(path, self._opened)

    def _opened(self, key: str | None) -> None:
        self._error_key = key
        self._show_error()

    def _show_error(self) -> None:
        key = self._error_key
        self._error.setText("" if key is None else self._catalog.t(key))
        self._error.setVisible(key is not None)

    def _apply_texts(self) -> None:
        self._previous.setText(self._catalog.t("problems.prev"))
        self._next.setText(self._catalog.t("problems.next"))
        self._retry_all.setText(self._catalog.t("problems.retry_all"))
        self._model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, COLUMNS - 1)
        self._show_error()
        self._redraw()
