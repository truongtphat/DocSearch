"""The Activity page (M5-T07, a tab since M8-T04): what is read now, the queue, the runs, problems.

It was the activity dialog opened from the status bar. Now it is a page of the main window's
stack. Only while it is shown does it read the run history (on the shell's one-second tick); the
problem list reads its page when shown. Stacked pages get show and hide events as the tab changes.
"""

from __future__ import annotations

from collections.abc import Callable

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
    resource_lines,
    run_rows,
)
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.problems_vm import ProblemsViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.gui.views.log_view import LogView
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.problem_list import ProblemListWidget

# Memory and processor figures are read every two seconds while the page is shown (M10-T07).
RESOURCE_REFRESH_MS = 2000

RUN_HEADER_KEYS = (
    "activity.col_kind",
    "activity.col_started",
    "activity.col_new",
    "activity.col_changed",
    "activity.col_deleted",
    "activity.col_failed",
)


class ActivityPage(QWidget):
    """Now, queue, run history, problem list and (M13-T22) the log: one tab each."""

    def __init__(
        self,
        shell: ShellViewModel,
        activity: ActivityViewModel,
        problems: ProblemsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        log: LogViewModel | None = None,
        on_save_logs: Callable[[], None] | None = None,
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
        self._log: LogView | None = None
        if log is not None:
            self._log = LogView(log, catalog, on_save_logs, self)
            self._tabs.addTab(self._log, "")
        self._app_use = QLabel(self)
        self._app_use.setProperty("role", "title")
        self._machine_use = QLabel(self)
        tiles = QHBoxLayout()
        tiles.addWidget(self._tile(self._now))
        tiles.addWidget(self._tile(self._queue))
        if activity.shows_resources:
            # Memory and processor use of DocSearch and of the PC (M10-T07).
            resources = self._tile(self._app_use)
            self._machine_use.setWordWrap(True)
            resources.body().addWidget(self._machine_use)
            tiles.addWidget(resources)
        layout = QVBoxLayout(self)
        layout.addLayout(tiles)
        layout.addWidget(self._tabs, 1)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._activity.refresh)
        self._resource_timer = QTimer(self)
        self._resource_timer.setInterval(RESOURCE_REFRESH_MS)
        self._resource_timer.timeout.connect(self._activity.refresh_resources)
        self._unsubscribers = [
            shell.subscribe(self._on_state),
            activity.subscribe(self._redraw_runs),
            activity.subscribe_resources(self._redraw_resources),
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
        self._resource_timer.start()
        self._activity.refresh()
        self._activity.refresh_resources()
        self._problems.refresh()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """Stop reading the run history while hidden."""
        self._timer.stop()
        self._resource_timer.stop()
        super().hideEvent(event)

    def dispose(self) -> None:
        """Stop listening to the view models; the main window is closing."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._problems.dispose()
        if self._log is not None:
            self._log.dispose()

    def show_log_tab(self) -> None:
        """Make the Log tab the current tab (no-op when the page has no log)."""
        if self._log is not None:
            self._tabs.setCurrentWidget(self._log)

    def log_view(self) -> LogView | None:
        """The Log tab's view, or None when the page was built without a log."""
        return self._log

    def now_text(self) -> str:
        """The "Now" line as shown."""
        return self._now.text()

    def queue_text(self) -> str:
        """The queue line as shown."""
        return self._queue.text()

    def resource_texts(self) -> tuple[str, str]:
        """The two lines of the Resources tile as shown."""
        return self._app_use.text(), self._machine_use.text()

    def run_row_count(self) -> int:
        """Rows of the run history shown."""
        return self._runs.rowCount()

    def _on_state(self, state: ShellState) -> None:
        self._now.setText(activity_now(state.status, self._catalog))
        self._queue.setText(
            self._catalog.t("activity.queue", count=f"{queue_pages(state.status):,}")
        )

    def _redraw_resources(self) -> None:
        app, machine = resource_lines(self._activity.resources, self._catalog)
        self._app_use.setText(app)
        self._machine_use.setText(machine)

    def _redraw_runs(self) -> None:
        rows = run_rows(self._activity.runs, self._catalog)
        self._runs.setRowCount(len(rows))
        for row, cells in enumerate(rows):
            for column, text in enumerate(cells):
                self._runs.setItem(row, column, QTableWidgetItem(text))

    def _apply_texts(self) -> None:
        self._tabs.setTabText(0, self._catalog.t("activity.tab_now"))
        self._tabs.setTabText(1, self._catalog.t("activity.tab_problems"))
        if self._log is not None:
            self._tabs.setTabText(2, self._catalog.t("log.title"))
        self._runs.setHorizontalHeaderLabels([self._catalog.t(key) for key in RUN_HEADER_KEYS])
        self._on_state(self._shell.state)
        self._redraw_resources()
