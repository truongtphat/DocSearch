"""The AI agents tab of the Settings window (M12-T06, D-086, D-094).

The page draws ``AgentsViewModel`` and forwards clicks. The only logic here is the consent loop:
each warning the view model asks for is shown in turn, and a declined warning cancels the flow.
The page reads the switch and the app list on its own one-second timer while it is shown; a
hidden page does not read (the main window's tick covers the badge).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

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
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.agents_vm import (
    AgentRow,
    AgentsError,
    AgentsViewModel,
    AgentWarning,
)
from docsearch.gui.views.agent_connect_dialog import AgentConnectDialog
from docsearch.gui.views.agent_warning_dialog import ask_agent_warning
from docsearch.gui.views.agents_table import (
    TABLE_HEADER_KEYS,
    RowActions,
    actions_for,
    row_cells,
)
from docsearch.gui.widgets.card import Card

AGENTS_REFRESH_MS: Final = 1000
ERROR_KEYS: Final[dict[AgentsError, str]] = {
    AgentsError.NOT_FOUND: "agents.error_not_found",
    AgentsError.FAILED: "agents.error_failed",
}


class AgentsPage(QWidget):
    """The switch, the app list with its three actions, and "How to connect"."""

    def __init__(
        self,
        vm: AgentsViewModel,
        catalog: Catalog,
        *,
        ask: Callable[[AgentWarning], bool] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._ask: Callable[[AgentWarning], bool] = ask or self._ask_dialog
        self._selected: str | None = None
        self._shown: tuple[str, ...] = ()
        self._filling = False
        self._build()
        self._timer = QTimer(self)
        self._timer.setInterval(AGENTS_REFRESH_MS)
        self._timer.timeout.connect(self._read_now)
        self._unsubscribers = [vm.subscribe(self._redraw), catalog.subscribe(self._apply_texts)]
        self._apply_texts()
        self._redraw()

    # --- building -------------------------------------------------------------------------
    def _build(self) -> None:
        self._intro = QLabel(self)
        self._intro.setProperty("role", "muted")
        self._intro.setWordWrap(True)
        self._status = QLabel(self)
        self._status.setProperty("role", "title")
        self._toggle = QPushButton(self)
        self._toggle.setProperty("primary", True)
        self._toggle.clicked.connect(self._on_toggle)
        self._warning_changed = QLabel(self)
        self._warning_changed.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self._status, 1)
        top.addWidget(self._toggle)
        self._table = self._build_table()
        self._none_yet = QLabel(self)
        self._none_yet.setProperty("role", "muted")
        self._approve = QPushButton(self)
        self._allow_text = QPushButton(self)
        self._revoke = QPushButton(self)
        self._approve.clicked.connect(self._on_approve)
        self._allow_text.clicked.connect(self._on_allow_text)
        self._revoke.clicked.connect(self._on_revoke)
        actions = QHBoxLayout()
        for button in (self._approve, self._allow_text, self._revoke):
            actions.addWidget(button)
        actions.addStretch(1)
        self._error = QLabel(self)
        self._error.setWordWrap(True)
        self._connect = QPushButton(self)
        self._connect.clicked.connect(self._on_connect)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(self._connect)
        card = Card("", self)
        card.body().addWidget(self._table)
        card.body().addWidget(self._none_yet)
        card.body().addLayout(actions)
        card.body().addWidget(self._error)
        layout = QVBoxLayout(self)
        layout.addWidget(self._intro)
        layout.addLayout(top)
        layout.addWidget(self._warning_changed)
        layout.addWidget(card, 1)
        layout.addLayout(bottom)

    def _build_table(self) -> QTableWidget:
        table = QTableWidget(0, len(TABLE_HEADER_KEYS), self)
        table.setFrameShape(QFrame.Shape.NoFrame)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        table.verticalHeader().setVisible(False)
        # Every column fits its (translated) header and text; the last one takes the spare width.
        header = table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(True)
        table.itemSelectionChanged.connect(self._on_selection)
        return table

    # --- timer and teardown -----------------------------------------------------------------
    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802 - Qt name
        """Start reading while visible; read once now."""
        super().showEvent(event)
        self._timer.start()
        self._read_now()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802 - Qt name
        """Stop reading while hidden."""
        self._timer.stop()
        super().hideEvent(event)

    def select_agent(self, name: str) -> None:
        """Select the row of the agent app ``name``; an unknown name clears the selection."""
        if name in self._shown:
            self._table.selectRow(self._shown.index(name))
        else:
            self._table.clearSelection()

    def timer_running(self) -> bool:
        """Whether the page reads on its own timer right now."""
        return self._timer.isActive()

    def dispose(self) -> None:
        """Stop reading and listening; the Settings window is closing."""
        self._timer.stop()
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _read_now(self) -> None:
        self._vm.tick(visible=True)

    # --- texts and drawing ------------------------------------------------------------------
    def _apply_texts(self) -> None:
        self._intro.setText(self._catalog.t("agents.intro"))
        self._connect.setText(self._catalog.t("agents.connect"))
        self._approve.setText(self._catalog.t("agents.approve"))
        self._allow_text.setText(self._catalog.t("agents.allow_text"))
        self._revoke.setText(self._catalog.t("agents.revoke"))
        self._warning_changed.setText(self._catalog.t("agents.warning_changed"))
        self._none_yet.setText(self._catalog.t("agents.none_yet"))
        self._table.setHorizontalHeaderLabels([self._catalog.t(k) for k in TABLE_HEADER_KEYS])
        self._redraw()

    def _redraw(self) -> None:
        state = self._vm.state
        self._status.setText(
            self._catalog.t("agents.status_on" if state.enabled else "agents.status_off")
        )
        toggle_key = "agents.turn_off" if state.enabled else "agents.turn_on"
        self._toggle.setText(self._catalog.t(toggle_key))
        self._warning_changed.setVisible(state.enabled and not state.warning_current)
        self._none_yet.setVisible(state.loaded and not state.rows)
        self._error.setText(self._error_text())
        self._fill_table(state.rows)
        self._update_buttons()

    def _error_text(self) -> str:
        error = self._vm.error
        return "" if error is None else self._catalog.t(ERROR_KEYS[error])

    def _fill_table(self, rows: tuple[AgentRow, ...]) -> None:
        self._filling = True
        try:
            self._table.setRowCount(len(rows))
            for index, row in enumerate(rows):
                for column, text in enumerate(row_cells(row, self._catalog)):
                    self._table.setItem(index, column, QTableWidgetItem(text))
            self._shown = tuple(row.name for row in rows)
            self._restore_selection()
        finally:
            self._filling = False

    def _restore_selection(self) -> None:
        if self._selected is not None and self._selected in self._shown:
            self._table.selectRow(self._shown.index(self._selected))
        else:
            self._selected = None
            self._table.clearSelection()

    def _update_buttons(self) -> None:
        actions: RowActions = actions_for(self._selected_row())
        self._approve.setEnabled(actions.approve)
        self._allow_text.setEnabled(actions.allow_text)
        self._revoke.setEnabled(actions.revoke)

    def _selected_row(self) -> AgentRow | None:
        for row in self._vm.state.rows:
            if row.name == self._selected:
                return row
        return None

    # --- handlers -----------------------------------------------------------------------------
    def _on_selection(self) -> None:
        if self._filling:
            return
        index = self._table.currentRow()
        self._selected = self._shown[index] if 0 <= index < len(self._shown) else None
        self._update_buttons()

    def _on_toggle(self) -> None:
        if self._vm.state.enabled:
            self._vm.disable()
            return
        self._vm.start_enable()
        self._run_consent()

    def _on_approve(self) -> None:
        if self._selected is not None:
            self._vm.start_approve(self._selected, allow_text=False)
            self._run_consent()

    def _on_allow_text(self) -> None:
        if self._selected is not None:
            self._vm.start_approve(self._selected, allow_text=True)
            self._run_consent()

    def _on_revoke(self) -> None:
        if self._selected is not None:
            self._vm.revoke(self._selected)

    def _on_connect(self) -> None:
        dialog = AgentConnectDialog(self._vm.connect_snippets(), self._catalog, self)
        dialog.exec()

    def _run_consent(self) -> None:
        """Show each warning the flow asks for; a declined one cancels the whole flow."""
        while (warning := self._vm.current_warning) is not None:
            if not self._ask(warning):
                self._vm.cancel_consent()
                return
            self._vm.accept_warning(True)

    def _ask_dialog(self, warning: AgentWarning) -> bool:
        return ask_agent_warning(self, self._catalog, warning)
