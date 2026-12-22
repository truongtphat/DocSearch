"""The AI agents tab of the Settings window (M12-T06, D-086, D-094, M14-T17).

The page draws ``AgentsViewModel``: a banner with the switch, one card per agent app with its two
switches, the recent calls and "How to connect". The only logic here is the consent loop and the
mapping of a switch click to an action. A click that does not change the model (a declined
warning, a cancelled confirmation) puts the switch back. The page reads on its own one-second
timer while it is shown; a hidden page does not read (the main window's tick covers the badge).
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QHideEvent, QShowEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget

from docsearch.domain.agent import AgentClientState
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import AGENTS_CONNECT, named
from docsearch.gui.viewmodels.agents_cards import AppCard, cards_for
from docsearch.gui.viewmodels.agents_types import AgentsError, AgentWarning
from docsearch.gui.viewmodels.agents_vm import AgentsViewModel
from docsearch.gui.views.agent_card import AgentCardWidget, CardHandlers
from docsearch.gui.views.agent_connect_dialog import AgentConnectDialog
from docsearch.gui.views.agent_warning_dialog import ask_agent_warning
from docsearch.gui.views.agents_activity_view import AgentsActivityView
from docsearch.gui.views.settings_sections import CONTENT_MAX_WIDTH_PX, scrolled
from docsearch.gui.widgets.agent_banner import AgentBanner

AGENTS_REFRESH_MS: Final = 1000
ERROR_KEYS: Final[dict[AgentsError, str]] = {
    AgentsError.NOT_FOUND: "agents.error_not_found",
    AgentsError.FAILED: "agents.error_failed",
}


def ask_revoke(parent: QWidget, catalog: Catalog, name: str) -> bool:
    """Ask before revoking ``name``; the name is plain text. True only for the revoke button."""
    box = QMessageBox(parent)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setWindowTitle(catalog.t("agents.revoke_title"))
    box.setText(catalog.t("agents.revoke_question", name=name))
    box.setInformativeText(catalog.t("agents.revoke_detail"))
    revoke = box.addButton(catalog.t("agents.revoke"), QMessageBox.ButtonRole.DestructiveRole)
    box.addButton(catalog.t("agents.keep"), QMessageBox.ButtonRole.RejectRole)
    box.exec()
    return box.clickedButton() is revoke


class AgentsPage(QWidget):
    """The banner, one card per agent app, the recent calls and "How to connect"."""

    def __init__(
        self,
        vm: AgentsViewModel,
        catalog: Catalog,
        *,
        ask: Callable[[AgentWarning], bool] | None = None,
        confirm: Callable[[str], bool] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._ask: Callable[[AgentWarning], bool] = ask or self._ask_dialog
        self._confirm: Callable[[str], bool] = confirm or self._confirm_dialog
        self._cards: list[AgentCardWidget] = []
        self._handlers = CardHandlers(
            details=self._on_details, text=self._on_text, revoke=self._on_revoke
        )
        self._build()
        self._timer = QTimer(self)
        self._timer.setInterval(AGENTS_REFRESH_MS)
        self._timer.timeout.connect(self._read_now)
        self._unsubscribers = [vm.subscribe(self._redraw), catalog.subscribe(self._apply_texts)]
        self._apply_texts()

    # --- building -------------------------------------------------------------------------
    def _build(self) -> None:
        self._banner = AgentBanner(self)
        self._banner.toggle.clicked.connect(self._on_toggle)
        self._intro = QLabel(self)
        self._intro.setProperty("role", "muted")
        self._intro.setWordWrap(True)
        self._warning_changed = QLabel(self)
        self._warning_changed.setWordWrap(True)
        self._cards_host = QWidget(self)
        self._cards_box = QVBoxLayout(self._cards_host)
        self._cards_box.setContentsMargins(0, 0, 0, 0)
        self._none_yet = QLabel(self)
        self._none_yet.setProperty("role", "muted")
        self._activity = AgentsActivityView(self._catalog, self._vm.turn_activity_page, self)
        self._error = QLabel(self)
        self._error.setWordWrap(True)
        self._connect = named(QPushButton(self), AGENTS_CONNECT)
        self._connect.clicked.connect(self._on_connect)
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        bottom.addWidget(self._connect)
        content = QWidget(self)
        content.setMaximumWidth(CONTENT_MAX_WIDTH_PX)
        layout = QVBoxLayout(content)
        layout.addWidget(self._intro)
        layout.addWidget(self._banner)
        layout.addWidget(self._warning_changed)
        layout.addWidget(self._cards_host)
        layout.addWidget(self._none_yet)
        layout.addWidget(self._activity)
        layout.addWidget(self._error)
        layout.addLayout(bottom)
        layout.addStretch(1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(scrolled(content, self))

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

    def timer_running(self) -> bool:
        """Whether the page reads on its own timer right now."""
        return self._timer.isActive()

    def card_widgets(self) -> tuple[AgentCardWidget, ...]:
        """The cards shown now, in service order."""
        return tuple(self._cards)

    def activity_view(self) -> AgentsActivityView:
        """The recent calls table of the page."""
        return self._activity

    def dispose(self) -> None:
        """Stop reading and listening; the Settings window is closing."""
        self._timer.stop()
        for unsubscribe in self._unsubscribers:
            unsubscribe()

    def _read_now(self) -> None:
        self._vm.tick(visible=True)
        self._vm.refresh_activity()

    # --- texts and drawing ------------------------------------------------------------------
    def _apply_texts(self) -> None:
        self._intro.setText(self._catalog.t("agents.intro"))
        self._connect.setText(self._catalog.t("agents.connect"))
        self._warning_changed.setText(self._catalog.t("agents.warning_changed"))
        self._none_yet.setText(self._catalog.t("agents.none_yet"))
        self._activity.apply_texts()
        for card in self._cards:
            card.apply_texts()
        self._redraw()

    def _redraw(self) -> None:
        state = self._vm.state
        self._banner.set_on(state.enabled)
        self._banner.title.setText(self._catalog.t(_banner_key(state.enabled, "title")))
        self._banner.line.setText(self._catalog.t(_banner_key(state.enabled, "line")))
        toggle_key = "agents.turn_off" if state.enabled else "agents.turn_on"
        self._banner.toggle.setText(self._catalog.t(toggle_key))
        self._warning_changed.setVisible(state.enabled and not state.warning_current)
        self._none_yet.setVisible(state.loaded and not state.rows)
        self._error.setText(self._error_text())
        self._fill_cards(cards_for(state.rows))
        self._activity.show_page(self._vm.activity_page)

    def _error_text(self) -> str:
        error = self._vm.error
        return "" if error is None else self._catalog.t(ERROR_KEYS[error])

    def _fill_cards(self, cards: tuple[AppCard, ...]) -> None:
        """One card per app. A card of an app that stays is kept and only updated; a new app gets
        a new card, a gone app loses its card, and the order follows the service."""
        known = {widget.name: widget for widget in self._cards}
        widgets: list[AgentCardWidget] = []
        for card in cards:
            widget = known.pop(card.name, None)
            if widget is None:
                widget = AgentCardWidget(card, self._catalog, self._handlers, self._cards_host)
            else:
                widget.update_card(card)
            widgets.append(widget)
        for gone in known.values():
            self._cards_box.removeWidget(gone)
            gone.deleteLater()
        if [widget.name for widget in widgets] != [widget.name for widget in self._cards]:
            for index, widget in enumerate(widgets):
                self._cards_box.removeWidget(widget)
                self._cards_box.insertWidget(index, widget)
        self._cards = widgets

    def _restore_switches(self) -> None:
        """Put every switch back to the value the model holds (after a declined action)."""
        for widget in self._cards:
            widget.sync_switches()

    # --- handlers -----------------------------------------------------------------------------
    def _on_toggle(self) -> None:
        if self._vm.state.enabled:
            self._vm.disable()
            return
        self._vm.start_enable()
        self._run_consent()

    def _on_details(self, name: str, on: bool) -> None:
        if on:
            self._vm.start_approve(name, allow_text=False)
            self._run_consent()
        elif self._confirm(name):
            self._vm.revoke(name)
        self._restore_switches()

    def _on_text(self, name: str, on: bool) -> None:
        if on:
            self._vm.start_approve(name, allow_text=True)
            self._run_consent()
        else:
            self._vm.remove_text(name)
        self._restore_switches()

    def _on_revoke(self, name: str) -> None:
        """Revoke after a confirmation; declining a pending app takes nothing away: no question."""
        if self._is_pending(name) or self._confirm(name):
            self._vm.revoke(name)
        self._restore_switches()

    def _is_pending(self, name: str) -> bool:
        return any(
            row.name == name and row.state is AgentClientState.PENDING
            for row in self._vm.state.rows
        )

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

    def _confirm_dialog(self, name: str) -> bool:
        return ask_revoke(self, self._catalog, name)


def _banner_key(enabled: bool, part: str) -> str:
    return f"agents.banner_{'on' if enabled else 'off'}_{part}"
