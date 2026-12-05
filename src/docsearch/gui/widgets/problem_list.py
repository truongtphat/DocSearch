"""The problem list (M5-T07): one page of files that could not be read, with Retry.

The table holds only the page the view model gives it. Each row with a file (see
``Problem.retryable``) gets a Retry button; "Retry all" re-queues every such file.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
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
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.widgets.card import Card

COLUMNS = 3  # reason, path, action
ACTION_COLUMN = 2
HEADER_KEYS = ("problems.col_reason", "problems.col_path", "problems.col_action")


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
        """Reason, path and the action column."""
        if parent is not None and parent.isValid():
            return 0
        return COLUMNS

    def data(
        self,
        index: QModelIndex | QPersistentModelIndex,
        role: int = Qt.ItemDataRole.DisplayRole,
    ) -> Any:
        """The text of a reason or path cell; the action column holds widgets, not text."""
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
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
    """Page navigation, the table, Retry per row and Retry all."""

    def __init__(
        self, problems: ProblemsViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._problems = problems
        self._catalog = catalog
        self._model = ProblemTableModel(catalog, self)
        self._table = QTableView(self)
        self._table.setModel(self._model)
        self._table.setFrameShape(QFrame.Shape.NoFrame)
        self._table.setAlternatingRowColors(False)
        self._table.setEditTriggers(QTableView.EditTrigger.NoEditTriggers)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._empty = QLabel(self)
        self._page_label = QLabel(self)
        self._previous = QPushButton(self)
        self._previous.clicked.connect(problems.previous_page)
        self._next = QPushButton(self)
        self._next.clicked.connect(problems.next_page)
        self._retry_all = QPushButton(self)
        self._retry_all.setProperty("primary", True)
        self._retry_all.clicked.connect(problems.retry_all)
        self._unsubscribe = problems.subscribe(self._redraw)
        catalog.subscribe(self._apply_texts)
        card = Card("", self)
        card.body().addWidget(self._empty)
        card.body().addWidget(self._table, 1)
        bar = QHBoxLayout()
        for widget in (self._previous, self._page_label, self._next):
            bar.addWidget(widget)
        bar.addStretch(1)
        bar.addWidget(self._retry_all)
        card.body().addLayout(bar)
        layout = QVBoxLayout(self)
        layout.addWidget(card)
        self._apply_texts()
        self._redraw()

    @property
    def row_count(self) -> int:
        """Rows shown now (at most one page)."""
        return self._model.rowCount()

    def retry_buttons(self) -> list[QPushButton]:
        """The Retry buttons of the rows shown now, in row order."""
        buttons: list[QPushButton] = []
        for row in range(self._model.rowCount()):
            widget = self._table.indexWidget(self._model.index(row, ACTION_COLUMN))
            if isinstance(widget, QPushButton):
                buttons.append(widget)
        return buttons

    def refresh(self) -> None:
        """Read the page again through the view model."""
        self._problems.refresh()

    def dispose(self) -> None:
        """Stop listening to the view model."""
        self._unsubscribe()

    def _redraw(self) -> None:
        page = self._problems.current
        self._model.set_rows(page.rows)
        for row, problem in enumerate(page.rows):
            if problem.retryable and problem.file_id is not None:
                button = QPushButton(self._catalog.t("problems.retry"), self._table)
                button.clicked.connect(partial(self._problems.retry, problem.file_id))
                self._table.setIndexWidget(self._model.index(row, ACTION_COLUMN), button)
        self._page_label.setText(
            self._catalog.t("problems.page", page=page.page + 1, pages=page.page_count)
        )
        self._previous.setEnabled(page.page > 0)
        self._next.setEnabled(page.page + 1 < page.page_count)
        self._retry_all.setEnabled(page.total > 0)
        self._empty.setText("" if page.total > 0 else self._catalog.t("problems.none"))
        self._empty.setVisible(page.total == 0)

    def _apply_texts(self) -> None:
        self._previous.setText(self._catalog.t("problems.prev"))
        self._next.setText(self._catalog.t("problems.next"))
        self._retry_all.setText(self._catalog.t("problems.retry_all"))
        self._model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, COLUMNS - 1)
        self._redraw()
