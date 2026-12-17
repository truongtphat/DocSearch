"""The Log tab's body (M13-T22): toolbar, table of entries, and the selected entry in full.

The view draws what :class:`LogViewModel` gives it. It reads the log only through the view model:
on show it refreshes, while shown a 2 s timer calls ``tick`` (the model reads only if Follow is on,
the tab is visible and the day is today), and on hide the timer stops. When Follow adds lines the
table keeps its scroll at the bottom unless the user scrolled up. Texts come from the catalog.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFontDatabase, QHideEvent, QShowEvent
from PySide6.QtWidgets import QLabel, QPlainTextEdit, QSplitter, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.log_rows import LogDetail, LogRow
from docsearch.gui.viewmodels.log_vm import FOLLOW_INTERVAL_MS, LogViewModel
from docsearch.gui.views.log_table import LogTableModel, LogTableView
from docsearch.gui.views.log_toolbar import LogToolbar
from docsearch.gui.widgets.card import Card

SPLIT_RATIO: Final = (3, 2)
SCROLL_SLACK_PX: Final = 2


def detail_text(catalog: Catalog, detail: LogDetail) -> str:
    """The selected entry in full: one labelled line per field, then the extra lines (traceback)."""
    lines = [
        f"{catalog.t('log.field_time')}: {detail.time}",
        f"{catalog.t('log.field_pid')}: {detail.pid}",
        f"{catalog.t('log.field_program')}: {detail.program}",
        f"{catalog.t('log.field_level')}: {detail.level}",
        f"{catalog.t('log.field_logger')}: {detail.logger}",
        f"{catalog.t('log.field_message')}: {detail.message}",
    ]
    if detail.extra:
        lines.append(f"{catalog.t('log.field_extra')}:")
        lines.extend(detail.extra)
    return "\n".join(lines)


class LogView(QWidget):
    """Toolbar, table and detail pane of the Log tab, drawn from one view model."""

    def __init__(
        self,
        vm: LogViewModel,
        catalog: Catalog,
        on_save_logs: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._rows: tuple[LogRow, ...] = ()
        self._picked: LogRow | None = None
        self._shown_detail: str | None = None
        self._syncing = False
        self._toolbar = LogToolbar(vm, catalog, on_save_logs, self)
        self._model = LogTableModel(catalog, self)
        self._table = LogTableView(self._model, self)
        self._detail = QPlainTextEdit(self)
        self._detail.setReadOnly(True)
        self._detail.setProperty("role", "code")
        self._detail.setFont(QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont))
        self._status = QLabel(self)
        self._status.setWordWrap(True)
        self._timer = QTimer(self)
        self._timer.setInterval(FOLLOW_INTERVAL_MS)
        self._timer.timeout.connect(self.poll)
        self._table.selectionModel().selectionChanged.connect(self._on_selection)
        self._unsubscribe = vm.subscribe(self._redraw)
        self._unsubscribe_texts = catalog.subscribe(self._apply_texts)
        self._build()
        self._apply_texts()
        self._redraw()

    def _build(self) -> None:
        splitter = QSplitter(Qt.Orientation.Vertical, self)
        splitter.addWidget(self._table)
        splitter.addWidget(self._detail)
        splitter.setStretchFactor(0, SPLIT_RATIO[0])
        splitter.setStretchFactor(1, SPLIT_RATIO[1])
        card = Card("", self)
        card.body().addWidget(self._toolbar)
        card.body().addWidget(splitter, 1)
        card.body().addWidget(self._status)
        layout = QVBoxLayout(self)
        layout.addWidget(card)

    # --- timer and visibility ----------------------------------------------------------------
    @property
    def timer_active(self) -> bool:
        """Whether the Follow timer runs (only while the tab is shown)."""
        return self._timer.isActive()

    def refresh(self) -> None:
        """Read the days and the newest entries again through the view model."""
        self._vm.refresh()

    def poll(self) -> None:
        """One Follow interval: the view model reads new lines only if they are shown."""
        self._vm.tick(visible=self.isVisible())

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Read the log now and start the Follow timer."""
        super().showEvent(event)
        self._timer.start()
        self._vm.refresh()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """Stop the Follow timer while the tab is hidden."""
        self._timer.stop()
        super().hideEvent(event)

    def dispose(self) -> None:
        """Stop the timer and listen to nothing; the window is closing."""
        self._timer.stop()
        self._unsubscribe()
        self._unsubscribe_texts()

    # --- drawing -----------------------------------------------------------------------------
    def _redraw(self) -> None:
        self._toolbar.redraw()
        bar = self._table.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - SCROLL_SLACK_PX
        self._rows = tuple(self._vm.rows)
        self._model.set_rows(self._rows)
        if at_bottom:
            self._table.scrollToBottom()
        self._sync_selection()
        self._show_detail()
        self._show_status()

    def _sync_selection(self) -> None:
        """Select the picked line again after a redraw; clear it when the model dropped it."""
        picked = self._picked
        self._syncing = True
        try:
            if self._vm.selected is None or picked is None or picked not in self._rows:
                self._picked = None
                self._table.clearSelection()
            else:
                self._table.selectRow(self._rows.index(picked))
        finally:
            self._syncing = False

    def _on_selection(self) -> None:
        if self._syncing:
            return
        indexes = self._table.selectionModel().selectedRows()
        if not indexes:
            self._picked = None
            self._vm.select(None)
            return
        self._picked = self._model.row_at(indexes[0].row())
        self._vm.select(self._picked.entry)

    def _show_detail(self) -> None:
        detail = self._vm.selected
        if detail is None:
            text = self._catalog.t("log.detail_hint")
        else:
            text = detail_text(self._catalog, detail)
        if text != self._shown_detail:
            self._shown_detail = text
            self._detail.setPlainText(text)

    def _show_status(self) -> None:
        if self._vm.error is not None:
            self._status.setProperty("role", "error")
            self._status.setText(self._catalog.t(self._vm.error))
        elif self._vm.notice is not None:
            self._status.setProperty("role", "muted")
            self._status.setText(self._catalog.t(self._vm.notice, count=self._vm.notice_count))
        else:
            self._status.setProperty("role", "muted")
            self._status.setText("")
        self._status.style().unpolish(self._status)
        self._status.style().polish(self._status)

    def _apply_texts(self) -> None:
        self._model.refresh_texts()
        self._toolbar.apply_texts()
        self._shown_detail = None
        self._redraw()
