"""One card per AI agent app (M14-T17): name, version, last use, status pill and two switches.

The card shows a :class:`AppCard`. A click on a switch or the revoke button calls the handler
the page gave; the switch then goes back to the value the card shows (a declined warning or a
cancelled confirmation leaves the old value). Redrawing with the same data changes nothing.
App names are plain text: they are never read as rich text, also in the tooltip.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from html import escape
from typing import Final

from PySide6.QtCore import QSignalBlocker, Qt
from PySide6.QtGui import QResizeEvent
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QPushButton, QWidget

from docsearch.domain.agent import AgentClientState
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    AGENT_CARD,
    AGENT_REVOKE,
    AGENT_SWITCH_DETAILS,
    AGENT_SWITCH_TEXT,
    named,
)
from docsearch.gui.viewmodels.agents_cards import AppCard
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.pill import StatusPill, Tone

TIME_FORMAT: Final = "%Y-%m-%d %H:%M"
STATE_TONES: Final[dict[AgentClientState, Tone]] = {
    AgentClientState.PENDING: Tone.WARNING,
    AgentClientState.APPROVED: Tone.SUCCESS,
    AgentClientState.REVOKED: Tone.NEUTRAL,
}
STATE_KEYS: Final[dict[AgentClientState, str]] = {
    AgentClientState.PENDING: "agents.state_pending",
    AgentClientState.APPROVED: "agents.state_approved",
    AgentClientState.REVOKED: "agents.state_revoked",
}


@dataclass(frozen=True, slots=True)
class CardHandlers:
    """What the card asks the page to do. The page decides; the card only reports the click."""

    details: Callable[[str, bool], None]
    text: Callable[[str, bool], None]
    revoke: Callable[[str], None]


def _last_used_text(value: datetime | None, catalog: Catalog) -> str:
    """The last-used line: the local time, or the text for an app that never made a call."""
    if value is None:
        return catalog.t("agents.card_never_used")
    return catalog.t("agents.card_last_used", time=value.astimezone().strftime(TIME_FORMAT))


def _plain_tooltip(name: str) -> str:
    """``name`` as a tooltip that wraps and shows markup in the name as plain characters."""
    return f"<p>{escape(name)}</p>"


def _revoke_key(state: AgentClientState) -> str:
    return "agents.decline" if state is AgentClientState.PENDING else "agents.revoke"


class AgentCardWidget(Card):
    """The card of one agent app. Built once per app; updated in place when its data changes."""

    def __init__(
        self, card: AppCard, catalog: Catalog, handlers: CardHandlers, parent: QWidget
    ) -> None:
        super().__init__("", parent)
        self.setObjectName(AGENT_CARD)
        self._catalog = catalog
        self._handlers = handlers
        self._card: AppCard | None = None
        self._full_name = card.name
        self._name = QLabel(self)
        self._name.setProperty("role", "title")
        self._name.setTextFormat(Qt.TextFormat.PlainText)
        self._pill = StatusPill("", Tone.NEUTRAL, self)
        self._meta = QLabel(self)
        self._meta.setProperty("role", "muted")
        self._meta.setTextFormat(Qt.TextFormat.PlainText)
        self._details = named(QCheckBox(self), AGENT_SWITCH_DETAILS)
        self._text = named(QCheckBox(self), AGENT_SWITCH_TEXT)
        self._revoke = named(ActionButton("", Variant.DANGER, parent=self), AGENT_REVOKE)
        self._details.clicked.connect(
            lambda checked: self._handlers.details(self._full_name, checked)
        )
        self._text.clicked.connect(lambda checked: self._handlers.text(self._full_name, checked))
        self._revoke.clicked.connect(lambda: self._handlers.revoke(self._full_name))
        head = QHBoxLayout()
        head.addWidget(self._name, 1)
        head.addWidget(self._pill)
        actions = QHBoxLayout()
        actions.addWidget(self._revoke)
        actions.addStretch(1)
        body = self.body()
        body.addLayout(head)
        body.addWidget(self._meta)
        body.addWidget(self._details)
        body.addWidget(self._text)
        body.addLayout(actions)
        self.update_card(card)
        self.apply_texts()

    @property
    def name(self) -> str:
        """The app's name, as it connected (plain text)."""
        return self._full_name

    @property
    def details_switch(self) -> QCheckBox:
        """The file-details switch."""
        return self._details

    @property
    def text_switch(self) -> QCheckBox:
        """The document-text switch."""
        return self._text

    @property
    def revoke_button(self) -> QPushButton:
        """Revoke for an approved app, Decline for a pending one; hidden once revoked."""
        return self._revoke

    @property
    def name_label(self) -> QLabel:
        """The name, cut to the card width (plain text)."""
        return self._name

    @property
    def status_pill(self) -> StatusPill:
        """The status pill: pending, approved or revoked."""
        return self._pill

    @property
    def card(self) -> AppCard | None:
        """The data the card shows now."""
        return self._card

    def update_card(self, card: AppCard) -> None:
        """Show ``card``. Only the parts whose data changed are set; the switches always follow."""
        if card != self._card:
            self._card = card
            self._full_name = card.name
            self._pill.set_text(self._catalog.t(STATE_KEYS[card.state]))
            self._pill.set_tone(STATE_TONES[card.state])
            self._set_meta()
            self._revoke.setVisible(card.revocable)
            self._revoke.setText(self._catalog.t(_revoke_key(card.state)))
            self._elide_name()
            self.setToolTip(_plain_tooltip(card.name))
        self.sync_switches()

    def apply_texts(self) -> None:
        """Set the switch and button texts from the catalog (after a language change)."""
        self._details.setText(self._catalog.t("agents.switch_details"))
        self._text.setText(self._catalog.t("agents.switch_text"))
        if self._card is not None:
            self._revoke.setText(self._catalog.t(_revoke_key(self._card.state)))
            self._pill.set_text(self._catalog.t(STATE_KEYS[self._card.state]))
            self._set_meta()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt name
        """Cut a long name to the width of the card."""
        super().resizeEvent(event)
        self._elide_name()

    def sync_switches(self) -> None:
        """Set the two switches to the values of the card shown (no signal is sent)."""
        card = self._card
        if card is None:
            return
        with QSignalBlocker(self._details), QSignalBlocker(self._text):
            self._details.setChecked(card.details_on)
            self._text.setChecked(card.text_on)
        self._text.setEnabled(card.text_enabled)

    def _set_meta(self) -> None:
        card = self._card
        if card is None:
            return
        version = self._catalog.t("agents.card_version", version=card.version)
        used = _last_used_text(card.last_used, self._catalog)
        self._meta.setText(self._catalog.t("agents.card_meta", version=version, used=used))

    def _elide_name(self) -> None:
        if self.contentsRect().width() <= 0:  # not laid out yet: the name is set whole
            self._name.setText(self._full_name)
            return
        width = max(self.contentsRect().width() - self._pill.width() - 24, 40)
        self._name.setText(
            self._name.fontMetrics().elidedText(self._full_name, Qt.TextElideMode.ElideRight, width)
        )
