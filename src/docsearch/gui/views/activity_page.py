"""The Activity page (M5-T07, a tab since M8-T04): what is read now, the queue, the runs, problems.

It was the activity dialog opened from the status bar. Now it is a page of the main window's
stack. Only while it is shown does it read the run history (on the shell's one-second tick); the
problem list reads its page when shown. Stacked pages get show and hide events as the tab changes.
"""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import (
    ActivityViewModel,
    activity_now,
    queue_pages,
    run_rows,
)
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.problem_list import ProblemListWidget

RUN_HEADER_KEYS = (
    "activity.col_kind",
    "activity.col_started",
    "activity.col_new",
    "activity.col_changed",
    "activity.col_deleted",
    "activity.col_failed",
)


class ActivityPage(QWidget):
    """Now, queue, run history (first tab) and the problem list (second tab)."""

    def __init__(
        self,
        shell: ShellViewModel,
        activity: ActivityViewModel,
        problems: ProblemsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._shell = shell
        self._activity = activity
        self._catalog = catalog
        self._now = QLabel(self)
        self._now.setProperty("role", "title")
        self._queue = QLabel(self)
        self._queue.setProperty("role", "title")
        self._runs = QTableWidget(0, len(RUN_HEADER_KEYS), self)
        self._runs.setFrameShape(QFrame.Shape.NoFrame)
        self._runs.setAlternatingRowColors(False)
        self._runs.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._runs.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self._problems = ProblemListWidget(problems, catalog, self)
        self._tabs = QTabWidget(self)
        self._tabs.addTab(self._history_page(), "")
        self._tabs.addTab(self._problems, "")
        tiles = QHBoxLayout()
        tiles.addWidget(self._tile(self._now))
        tiles.addWidget(self._tile(self._queue))
        layout = QVBoxLayout(self)
        layout.addLayout(tiles)
        layout.addWidget(self._tabs, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._activity.refresh)
        self._unsubscribers = [
            shell.subscribe(self._on_state),
            activity.subscribe(self._redraw_runs),
        ]
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._on_state(shell.state)
        self._redraw_runs()

    def _tile(self, label: QLabel) -> Card:
        """A card with one big line of text (the Now or the Queue figure)."""
        card = Card("", self)
        label.setWordWrap(True)
        card.body().addWidget(label)
        return card

    def _history_page(self) -> QWidget:
        page = QWidget(self)
        layout = QVBoxLayout(page)
        card = Card("", page)
        card.body().addWidget(self._runs)
        layout.addWidget(card)
        return page

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Start reading the run history while visible; read the problems now."""
        super().showEvent(event)
        self._timer.start()
        self._activity.refresh()
        self._problems.refresh()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """Stop reading the run history while hidden."""
        self._timer.stop()
        super().hideEvent(event)

    def dispose(self) -> None:
        """Stop listening to the view models; the main window is closing."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._problems.dispose()

    def now_text(self) -> str:
        """The "Now" line as shown."""
        return self._now.text()

    def queue_text(self) -> str:
        """The queue line as shown."""
        return self._queue.text()

    def run_row_count(self) -> int:
        """Rows of the run history shown."""
        return self._runs.rowCount()

    def _on_state(self, state: ShellState) -> None:
        self._now.setText(activity_now(state.status, self._catalog))
        self._queue.setText(
            self._catalog.t("activity.queue", count=f"{queue_pages(state.status):,}")
        )

    def _redraw_runs(self) -> None:
        rows = run_rows(self._activity.runs, self._catalog)
        self._runs.setRowCount(len(rows))
        for row, cells in enumerate(rows):
            for column, text in enumerate(cells):
                self._runs.setItem(row, column, QTableWidgetItem(text))

    def _apply_texts(self) -> None:
        self._tabs.setTabText(0, self._catalog.t("activity.tab_now"))
        self._tabs.setTabText(1, self._catalog.t("activity.tab_problems"))
        self._runs.setHorizontalHeaderLabels([self._catalog.t(key) for key in RUN_HEADER_KEYS])
        self._on_state(self._shell.state)
