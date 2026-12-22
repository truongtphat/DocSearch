"""Page 1 of the first-run wizard: the language, as two large cards (M14-T18).

The title and the hint name both languages, whatever the current one is (their texts are the same
in both catalogs). The cards are checkable push buttons in one exclusive group. The arrow keys move
to the other card and choose it, as radio buttons do; Space chooses the focused card. Choosing a
card tells the view model, which switches every text of the wizard.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
    QWizardPage,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import WIZARD_LANGUAGE_CARD_NAMES
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.widgets.card import Card

# The cards in this order: Vietnamese first, as the app is written for Vietnamese users.
LANGUAGE_ORDER: Final = ("vi", "en")
CARD_ROLE: Final = "language-card"
PREVIOUS_KEYS: Final = (Qt.Key.Key_Left, Qt.Key.Key_Up)
NEXT_KEYS: Final = (Qt.Key.Key_Right, Qt.Key.Key_Down)


class LanguageCard(QPushButton):
    """One language: a checkable card. The arrow keys ask the page for the neighbouring card."""

    step_requested = Signal(int)

    def __init__(self, code: str, name: str, parent: QWidget) -> None:
        super().__init__(name, parent)
        self.code = code
        self.setCheckable(True)
        self.setProperty("role", CARD_ROLE)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        step = _arrow_step(event.key())
        if step == 0:
            super().keyPressEvent(event)
            return
        self.step_requested.emit(step)
        event.accept()


def _arrow_step(key: int) -> int:
    """-1 for Left or Up, +1 for Right or Down, 0 for any other key."""
    if key in PREVIOUS_KEYS:
        return -1
    if key in NEXT_KEYS:
        return 1
    return 0


class LanguagePage(QWizardPage):
    """Page 1: the two language cards; the one of the view model's language is checked."""

    def __init__(self, vm: WizardViewModel, catalog: Catalog, parent: QWidget) -> None:
        super().__init__(parent)
        self._vm = vm
        self.setTitle(catalog.t("wizard.page_language"))
        names = dict(catalog.available())
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._cards: list[LanguageCard] = []
        for code in LANGUAGE_ORDER:
            if code in names:
                self._add_card(code, names[code])
        hint = QLabel(catalog.t("wizard.language_hint"), self)
        hint.setWordWrap(True)
        row = QHBoxLayout()
        for card in self._cards:
            row.addWidget(card)
        card_frame = Card("", self)
        card_frame.body().addWidget(hint)
        card_frame.body().addLayout(row)
        layout = QHBoxLayout(self)
        layout.addWidget(card_frame)
        self._show_choice()

    def initializePage(self) -> None:  # noqa: N802 - Qt name
        """Show the language the view model has, each time the page is entered."""
        self._show_choice()

    def cards(self) -> tuple[LanguageCard, ...]:
        """The language cards, Vietnamese first."""
        return tuple(self._cards)

    def _add_card(self, code: str, name: str) -> None:
        card = LanguageCard(code, name, self)
        card.setObjectName(WIZARD_LANGUAGE_CARD_NAMES.get(code, ""))
        self._group.addButton(card)
        card.clicked.connect(lambda _checked=False, code=code: self._vm.set_language(code))
        index = len(self._cards)
        card.step_requested.connect(lambda step, index=index: self._move(index, step))
        self._cards.append(card)

    def _move(self, index: int, step: int) -> None:
        target = self._cards[(index + step) % len(self._cards)]
        target.setFocus(Qt.FocusReason.OtherFocusReason)
        target.click()

    def _show_choice(self) -> None:
        for card in self._cards:
            card.setChecked(card.code == self._vm.language)
