"""The "Recent activity" table of the AI agents section (M14-T17): ten rows a page, newest first.

Time, app, tool in plain words and allowed or blocked. A muted line says that searches and document
text are never recorded. The table is plain text throughout, so an app name is never rich text.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from docsearch.domain.agent import AgentCall
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import AGENTS_ACTIVITY
from docsearch.gui.viewmodels.agents_activity import ACTIVITY_PAGE_SIZE, ActivityPage
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.plain_table import apply_plain_table, fit_height

ACTIVITY_HEADER_KEYS: Final = (
    "agents.activity_col_time",
    "agents.activity_col_app",
    "agents.activity_col_tool",
    "agents.activity_col_access",
)
KNOWN_TOOLS: Final = frozenset(
    {"search_documents", "read_page", "get_invoices", "index_status", "get_contracts"}
)
TIME_FORMAT: Final = "%Y-%m-%d %H:%M:%S"


def tool_key(tool: str) -> str:
    """The catalog key of a tool's plain name; any name not registered reads as unknown."""
    return f"agents.tool_{tool}" if tool in KNOWN_TOOLS else "agents.tool_unknown"


class AgentsActivityView(Card):
    """The table, its page buttons and the muted note. Shows one :class:`ActivityPage`."""

    def __init__(self, catalog: Catalog, turn: Callable[[int], None], parent: QWidget) -> None:
        super().__init__("", parent)
        self.setObjectName(AGENTS_ACTIVITY)
        self._catalog = catalog
        self._turn = turn
        self._shown: tuple[AgentCall, ...] | None = None
        self._note = QLabel(self)
        self._note.setProperty("role", "muted")
        self._note.setWordWrap(True)
        self._note.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._table = QTableWidget(0, len(ACTIVITY_HEADER_KEYS), self)
        self._table.setFrameShape(QFrame.Shape.NoFrame)
        self._table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._table.verticalHeader().setVisible(False)
        header = self._table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)  # the app name elides
        header.setStretchLastSection(False)
        self._table.setTextElideMode(Qt.TextElideMode.ElideRight)
        apply_plain_table(self._table)
        self._prev = QPushButton(self)
        self._next = QPushButton(self)
        self._position = QLabel(self)
        self._position.setProperty("role", "muted")
        self._prev.clicked.connect(lambda: self._turn(-1))
        self._next.clicked.connect(lambda: self._turn(1))
        pager = QHBoxLayout()
        pager.addWidget(self._prev)
        pager.addWidget(self._position)
        pager.addWidget(self._next)
        pager.addStretch(1)

        body = self.body()
        body.addWidget(self._note)
        body.addWidget(self._table)
        body.addLayout(pager)
        self.apply_texts()

    def apply_texts(self) -> None:
        """Set every text from the catalog (after a language change)."""
        self.set_title(self._catalog.t("agents.activity_title"))
        self._note.setText(self._catalog.t("agents.activity_note"))
        self._table.setHorizontalHeaderLabels(
            [self._catalog.t(key) for key in ACTIVITY_HEADER_KEYS]
        )
        self._prev.setText(self._catalog.t("agents.activity_prev"))
        self._next.setText(self._catalog.t("agents.activity_next"))
        self._shown = None

    def show_page(self, page: ActivityPage) -> None:
        """Fill the table with ``page``; a page equal to the one shown is not redrawn."""
        self._prev.setEnabled(page.page > 0)
        self._next.setEnabled(page.page + 1 < page.page_count)
        self._position.setText(
            self._catalog.t("agents.activity_page", page=page.page + 1, count=page.page_count)
        )
        if page.rows == self._shown:
            return
        self._shown = page.rows
        self._table.setRowCount(len(page.rows))
        for row, call in enumerate(page.rows):
            for column, text in enumerate(self._cells(call)):
                self._table.setItem(row, column, QTableWidgetItem(text))
        self._table.resizeRowsToContents()
        fit_height(self._table, max_rows=ACTIVITY_PAGE_SIZE)

    def row_count(self) -> int:
        """The rows the table shows now."""
        return self._table.rowCount()

    def header_text(self, column: int) -> str:
        """The header label of one column (for tests and the language check)."""
        item = self._table.horizontalHeaderItem(column)
        return "" if item is None else item.text()

    def cell_text(self, row: int, column: int) -> str:
        """The text of one cell (for tests and the screenshot check)."""
        item = self._table.item(row, column)
        return "" if item is None else item.text()

    def _cells(self, call: AgentCall) -> tuple[str, str, str, str]:
        access = "agents.activity_allowed" if call.allowed else "agents.activity_blocked"
        return (
            call.at.astimezone().strftime(TIME_FORMAT),
            call.client,
            self._catalog.t(tool_key(call.tool)),
            self._catalog.t(access),
        )
