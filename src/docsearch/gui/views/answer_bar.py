"""The answers to the chosen field of a record (M15-T23, shared by M15-T36): Confirm, Correct,
Reject and Undo.

Each button is enabled only when the view model says the answer is allowed now, and never while an
answer runs. Correct opens a line edit under the buttons, filled with the value in use: Enter sends
it (the page decides what to do), Esc closes it without saving. The keys of the answers belong to
the field list (see ``record_detail_pane``); the tooltips here show them. No rule lives here. The
texts and the object names of the Contracts and the Invoices screens come from outside.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import named
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.polish import set_properties

KEY_CONFIRM: Final = "C"
KEY_CORRECT: Final = "E"
KEY_REJECT: Final = "R"
KEY_UNDO: Final = "U"
# The answer, its catalog key of the button and the key shown in its tooltip. The words of the
# buttons are the same on both screens: one answer has one word.
_ANSWERS: Final[dict[str, tuple[str, str]]] = {
    "confirm": ("contracts.button_confirm", KEY_CONFIRM),
    "correct": ("contracts.button_correct", KEY_CORRECT),
    "reject": ("contracts.button_reject", KEY_REJECT),
    "undo": ("contracts.button_undo", KEY_UNDO),
}


@dataclass(frozen=True, slots=True)
class BarNames:
    """The object names of the answer buttons and of the correction line."""

    confirm: str
    correct: str
    reject: str
    undo: str
    correction: str


@dataclass(frozen=True, slots=True)
class BarTexts:
    """The catalog keys of the correction line's label, its hint and its accessible name."""

    correct_label: str
    correct_hint: str
    a11y_correct: str


class CorrectionEdit(QLineEdit):
    """The line edit of a correction: Esc is reported (the bar closes it); Enter is the default."""

    escape_pressed = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        """Esc closes the correction without saving; every other key is the line edit's own."""
        if event.key() == Qt.Key.Key_Escape:
            self.escape_pressed.emit()
            return
        super().keyPressEvent(event)


class AnswerBar(QWidget):
    """Four answer buttons in a row, and the correction line under them while it is open."""

    confirm_requested = Signal()
    correction_open_requested = Signal()
    correct_requested = Signal(str)
    reject_requested = Signal()
    undo_requested = Signal()
    correction_closed = Signal()

    def __init__(
        self,
        catalog: Catalog,
        *,
        names: BarNames,
        texts: BarTexts,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._texts = texts
        self._allowed: dict[str, bool] = dict.fromkeys(_ANSWERS, False)
        self._busy = False
        self._focus_back = False
        self._title = QLabel(self)
        self._title.setWordWrap(True)
        self._buttons: dict[str, QPushButton] = {
            "confirm": named(ActionButton(variant=Variant.PRIMARY, parent=self), names.confirm),
            "correct": named(ActionButton(variant=Variant.SECONDARY, parent=self), names.correct),
            "reject": named(ActionButton(variant=Variant.SECONDARY, parent=self), names.reject),
            "undo": named(ActionButton(variant=Variant.GHOST, parent=self), names.undo),
        }
        self._correction_label = QLabel(self)
        set_properties(self._correction_label, {"role": "muted"})
        self._correction = named(CorrectionEdit(self), names.correction)
        self._correction.setMinimumWidth(160)
        self._build_layout()
        self._buttons["confirm"].clicked.connect(
            lambda _checked=False: self.confirm_requested.emit()
        )
        self._buttons["correct"].clicked.connect(
            lambda _checked=False: self.correction_open_requested.emit()
        )
        self._buttons["reject"].clicked.connect(lambda _checked=False: self.reject_requested.emit())
        self._buttons["undo"].clicked.connect(lambda _checked=False: self.undo_requested.emit())
        self._correction.returnPressed.connect(self._send_correction)
        self._correction.escape_pressed.connect(self._cancel_correction)
        self._hide_correction()
        self.apply_texts()

    def _build_layout(self) -> None:
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        row.addWidget(self._title, 1)
        for button in self._buttons.values():
            row.addWidget(button)
        column.addLayout(row)
        correction = QHBoxLayout()
        correction.addWidget(self._correction_label)
        correction.addWidget(self._correction, 1)
        column.addLayout(correction)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """The button texts, their tooltips with the keys, and the correction labels."""
        catalog = self._catalog
        for name, (key, letter) in _ANSWERS.items():
            button = self._buttons[name]
            text = catalog.t(key)
            button.setText(text)
            button.setAccessibleName(text)
            button.setToolTip(catalog.t("contracts.tip_action", action=text, shortcut=letter))
        self._correction_label.setText(catalog.t(self._texts.correct_label))
        self._correction.setAccessibleName(catalog.t(self._texts.a11y_correct))
        self._correction.setToolTip(catalog.t(self._texts.correct_hint))

    def set_title(self, text: str) -> None:
        """The line before the buttons: the name of the chosen field, or what to do first."""
        self._title.setText(text)

    # --- state -----------------------------------------------------------------------------
    def set_allowed(self, *, confirm: bool, correct: bool, reject: bool, undo: bool) -> None:
        """Say which answers may be given now; the buttons follow, unless an answer runs."""
        self._allowed = {"confirm": confirm, "correct": correct, "reject": reject, "undo": undo}
        self._refresh()

    def set_busy(self, busy: bool) -> None:
        """While an answer runs, every answer and the correction line are disabled.

        A disabled widget loses the keyboard focus, so the correction line remembers that it had
        it and takes it back when the answer is over (a refused text is still there to fix).
        """
        if busy and not self._busy:
            self._focus_back = self._correction.hasFocus()
        self._busy = busy
        self._refresh()
        if not busy and self._focus_back:
            self._focus_back = False
            if self.is_correcting():
                self._correction.setFocus()

    def focus_chain(self) -> list[QWidget]:
        """The four answer buttons in keyboard order."""
        return list(self._buttons.values())

    def is_enabled_answer(self, name: str) -> bool:
        """True when the answer ``name`` (confirm, correct, reject, undo) is enabled now."""
        return self._buttons[name].isEnabled()

    def _refresh(self) -> None:
        for name, button in self._buttons.items():
            button.setEnabled(self._allowed[name] and not self._busy)
        self._correction.setEnabled(not self._busy)

    # --- correction ------------------------------------------------------------------------
    def open_correction(self, value: str) -> None:
        """Show the correction line with ``value`` in it, and give it the keyboard focus."""
        self._correction.setText(value)
        self._correction_label.setVisible(True)
        self._correction.setVisible(True)
        self._correction.setFocus()

    def close_correction(self) -> None:
        """Hide the correction line without saving it; the focus is left where it is."""
        if self.is_correcting():
            self._hide_correction()

    def _cancel_correction(self) -> None:
        """Esc: the line closes without saving, and the focus goes back to the field list."""
        if self.is_correcting():
            self._hide_correction()
            self.correction_closed.emit()

    def is_correcting(self) -> bool:
        """True while the correction line is open, also while this pane is hidden by its tab."""
        return not self._correction.isHidden()

    def correction_text(self) -> str:
        """The text in the correction line."""
        return self._correction.text()

    def _hide_correction(self) -> None:
        self._correction.setVisible(False)
        self._correction_label.setVisible(False)

    def _send_correction(self) -> None:
        self.correct_requested.emit(self._correction.text())
