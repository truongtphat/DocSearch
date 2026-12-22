"""The "Lịch sử" card of the Overview (M14-T15): what is read now, the queue, the run history.

It holds the lines and the runs table of the former Activity tab, with the same data and columns.
The memory and processor lines move here for now (M14-T16 moves them to the IT section). The
"Xem nhật ký" button opens the log in its own window (:class:`LogWindow`), built once and reused.

Reads follow the rule of the old tab: the run history on the shell's one-second tick and the
resources every two seconds, and only while the card is shown.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QTimer
from PySide6.QtGui import QHideEvent, QShowEvent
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

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.activity_vm import (
    ActivityViewModel,
    activity_now,
    queue_pages,
    resource_lines,
    run_rows,
)
from docsearch.gui.viewmodels.log_vm import LogViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState
from docsearch.gui.views.log_window import LogWindow
from docsearch.gui.views.shell_window import REFRESH_MS
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.plain_table import apply_plain_table, fit_height

# Memory and processor figures are read every two seconds while the card is shown (M10-T07).
RESOURCE_REFRESH_MS = 2000

RUN_HEADER_KEYS = (
    "activity.col_kind",
    "activity.col_started",
    "activity.col_new",
    "activity.col_changed",
    "activity.col_deleted",
    "activity.col_failed",
)


class ShellSource(Protocol):
    """The part of ``ShellViewModel`` the card reads: its state and its change events."""

    @property
    def state(self) -> ShellState:
        """The state read by the last shell refresh."""
        ...

    def subscribe(self, callback: Callable[[ShellState], None]) -> Callable[[], None]:
        """Call ``callback`` after every shell read; returns an unsubscribe function."""
        ...


class HistoryCard(Card):
    """Now, queue, memory and processor lines, the run history and the button of the log."""

    def __init__(
        self,
        shell: ShellSource,
        activity: ActivityViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        log: LogViewModel | None = None,
        on_save_logs: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent=parent)
        self._shell = shell
        self._activity = activity
        self._catalog = catalog
        self._log = log
        self._on_save_logs = on_save_logs
        self._log_window: LogWindow | None = None
        self._now = QLabel(self)
        self._now.setWordWrap(True)
        self._queue = QLabel(self)
        self._queue.setWordWrap(True)
        self._app_use = QLabel(self)
        self._app_use.setVisible(activity.shows_resources)
        self._machine_use = QLabel(self)
        self._machine_use.setWordWrap(True)
        self._machine_use.setVisible(activity.shows_resources)
        self._runs = QTableWidget(0, len(RUN_HEADER_KEYS), self)
        self._runs.setFrameShape(QFrame.Shape.NoFrame)
        self._runs.setAlternatingRowColors(False)
        self._runs.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._runs.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        apply_plain_table(self._runs)
        self._runs.verticalHeader().setVisible(False)
        self._log_button = QPushButton(self)
        self._log_button.clicked.connect(lambda _checked=False: self.open_log())
        self._log_button.setVisible(log is not None)
        self._timer = QTimer(self)
        self._timer.setInterval(REFRESH_MS)
        self._timer.timeout.connect(self._activity.refresh)
        self._resource_timer = QTimer(self)
        self._resource_timer.setInterval(RESOURCE_REFRESH_MS)
        self._resource_timer.timeout.connect(self._activity.refresh_resources)
        self._build()
        self._unsubscribers = [
            shell.subscribe(self._on_state),
            activity.subscribe(self._redraw_runs),
            activity.subscribe_resources(self._redraw_resources),
            catalog.subscribe(self._apply_texts),
        ]
        self._apply_texts()
        self._on_state(shell.state)
        self._redraw_runs()

    def _build(self) -> None:
        layout = self.body()
        layout.addWidget(self._now)
        layout.addWidget(self._queue)
        layout.addWidget(self._app_use)
        layout.addWidget(self._machine_use)
        layout.addWidget(self._runs)
        bar = QHBoxLayout()
        bar.addStretch(1)
        bar.addWidget(self._log_button)
        layout.addLayout(bar)

    # --- reading and visibility --------------------------------------------------------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Start reading while shown: the run history and the resources, now and on the timers."""
        super().showEvent(event)
        self._timer.start()
        self._resource_timer.start()
        self._activity.refresh()
        self._activity.refresh_resources()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """Stop reading while hidden."""
        self._timer.stop()
        self._resource_timer.stop()
        super().hideEvent(event)

    def dispose(self) -> None:
        """Stop listening to the view models and close the log window; the window is closing."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        if self._log_window is not None:
            self._log_window.dispose()
            self._log_window.close()

    def open_log(self) -> None:
        """Show the log window; it is built the first time and reused while it exists."""
        if self._log is None:
            return
        if self._log_window is None:
            self._log_window = LogWindow(self._log, self._catalog, self._on_save_logs, self)
        self._log_window.show()
        self._log_window.raise_()
        self._log_window.activateWindow()

    # --- what the tests and the screenshots read ---------------------------------------------
    def log_window(self) -> LogWindow | None:
        """The log window, once it has been opened; ``None`` before that."""
        return self._log_window

    def log_button(self) -> QPushButton:
        """The "Xem nhật ký" button."""
        return self._log_button

    def now_text(self) -> str:
        """The "Now" line as shown."""
        return self._now.text()

    def queue_text(self) -> str:
        """The queue line as shown."""
        return self._queue.text()

    def resource_texts(self) -> tuple[str, str]:
        """The two lines of the memory and processor figures as shown."""
        return self._app_use.text(), self._machine_use.text()

    def run_row_count(self) -> int:
        """Rows of the run history shown."""
        return self._runs.rowCount()

    # --- drawing -----------------------------------------------------------------------------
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
        fit_height(self._runs)

    def _apply_texts(self) -> None:
        self.set_title(self._catalog.t("overview.history_card"))
        self._log_button.setText(self._catalog.t("log.view"))
        self._runs.setHorizontalHeaderLabels([self._catalog.t(key) for key in RUN_HEADER_KEYS])
        self._on_state(self._shell.state)
        self._redraw_resources()
