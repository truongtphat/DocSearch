"""The text fields of a filter panel (M13-T11, moved here by M15-T23): one line edit per filter, and
one single-shot timer that applies the typed text.

A text field applies on Enter or after ``DEBOUNCE_MS`` without typing, never per key. The panel
hands the texts of all its fields to ``on_apply``; a field that is being typed in, or waits for its
debounce, keeps its text when the panel is drawn again. Both filter panels (Invoices and Contracts)
use this module, so their behaviour stays the same. No rule lives here.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Final

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLineEdit, QWidget

DEBOUNCE_MS: Final = 400
FIELD_MIN_PX: Final = 60


class FilterFields:
    """The line edits of one panel, keyed by filter name, and the timer that applies them."""

    def __init__(self, parent: QWidget, on_apply: Callable[[dict[str, str]], None]) -> None:
        self._parent = parent
        self._on_apply = on_apply
        self._dirty: set[str] = set()
        self._timer = QTimer(parent)
        self._timer.setSingleShot(True)
        self._timer.setInterval(DEBOUNCE_MS)
        self._timer.timeout.connect(self._apply)
        self.edits: dict[str, QLineEdit] = {}

    def edit(self, name: str) -> QLineEdit:
        """A line edit for filter ``name``; its text applies on Enter or after the debounce."""
        line = QLineEdit(self._parent)
        line.setMinimumWidth(FIELD_MIN_PX)
        line.textEdited.connect(lambda _text, name=name: self._typed(name))
        line.returnPressed.connect(self.apply_now)
        self.edits[name] = line
        return line

    def show(self, name: str, value: str) -> None:
        """Set field ``name`` to ``value``, unless the user is typing in it (edit pending)."""
        edit = self.edits[name]
        if name in self._dirty or edit.hasFocus() or edit.text() == value:
            return
        edit.setText(value)

    def apply_now(self) -> None:
        """Apply every text at once; a pending debounce is cancelled."""
        self._timer.stop()
        self._apply()

    def drop_pending(self) -> None:
        """Forget the typed text that waits for its debounce (Reset does this first)."""
        self._timer.stop()
        self._dirty.clear()

    def stop(self) -> None:
        """Stop the pending debounce; the panel is closing."""
        self._timer.stop()

    def _typed(self, name: str) -> None:
        """A key went into a text field: remember it, and apply after the debounce."""
        self._dirty.add(name)
        self._timer.start()

    def _apply(self) -> None:
        self._dirty.clear()
        self._on_apply({name: edit.text() for name, edit in self.edits.items()})
