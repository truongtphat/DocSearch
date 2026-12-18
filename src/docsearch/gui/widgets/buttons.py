"""Action buttons in the four variants of the theme (M14-T04): primary, secondary, ghost, danger.

The variant is only a dynamic property; the colours are in the stylesheet (M14-T02). A danger
button made by :class:`ConfirmButton` asks for a second click before it emits ``confirmed``.
"""

from __future__ import annotations

from collections.abc import Callable
from enum import StrEnum
from typing import Final

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QFocusEvent, QKeyEvent
from PySide6.QtWidgets import QPushButton, QWidget

from docsearch.gui.widgets.polish import set_properties
from docsearch.gui.widgets.tooltips import tooltip_text

DEFAULT_CONFIRM_TIMEOUT_MS: Final = 4000


class Variant(StrEnum):
    """The look of an action button; the stylesheet has a rule for each of them."""

    PRIMARY = "primary"
    SECONDARY = "secondary"
    GHOST = "ghost"
    DANGER = "danger"


_VARIANT_PROPERTIES: Final[dict[Variant, dict[str, str | None]]] = {
    Variant.PRIMARY: {"primary": "true", "variant": None},
    Variant.SECONDARY: {"primary": None, "variant": None},
    Variant.GHOST: {"primary": None, "variant": "ghost"},
    Variant.DANGER: {"primary": None, "variant": "danger"},
}


class ActionButton(QPushButton):
    """A push button whose look is one :class:`Variant`; ``shortcut`` is shown in the tooltip."""

    def __init__(
        self,
        text: str = "",
        variant: Variant = Variant.SECONDARY,
        *,
        tooltip: str = "",
        shortcut: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self._variant = variant
        self.set_variant(variant)
        text_for_tip = tooltip_text(tooltip, shortcut)
        if text_for_tip:
            self.setToolTip(text_for_tip)

    @property
    def variant(self) -> Variant:
        """The variant the button is styled with."""
        return self._variant

    def set_variant(self, variant: Variant) -> None:
        """Switch the look; the properties of the old variant are removed, then it is restyled."""
        self._variant = variant
        set_properties(self, _VARIANT_PROPERTIES[variant])


class ConfirmButton(ActionButton):
    """A danger button: the first click arms it, a second click within the timeout emits.

    While armed the button shows ``confirm_text``. The arming ends on a timeout, on Esc, when the
    focus leaves the button, or on the confirming click. ``confirmed`` is emitted once per
    confirmation.
    """

    confirmed = Signal()

    def __init__(
        self,
        text: str,
        *,
        confirm_text: str,
        timeout_ms: int = DEFAULT_CONFIRM_TIMEOUT_MS,
        timer_factory: Callable[[], QTimer] = QTimer,
        tooltip: str = "",
        shortcut: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, Variant.DANGER, tooltip=tooltip, shortcut=shortcut, parent=parent)
        self._idle_text = text
        self._confirm_text = confirm_text
        self._armed = False
        self._timer = timer_factory()
        self._timer.setParent(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(timeout_ms)
        self._timer.timeout.connect(self.disarm)
        self.clicked.connect(self._on_clicked)

    @property
    def armed(self) -> bool:
        """True between the first click and the end of the confirmation window."""
        return self._armed

    def disarm(self) -> None:
        """Leave the armed state and show the normal text again. Does nothing when not armed."""
        if not self._armed:
            return
        self._timer.stop()
        self._armed = False
        self.setText(self._idle_text)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802 - Qt name
        if self._armed and event.key() == Qt.Key.Key_Escape:
            self.disarm()
            event.accept()
            return
        super().keyPressEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:  # noqa: N802 - Qt name
        self.disarm()
        super().focusOutEvent(event)

    def _on_clicked(self) -> None:
        if not self._armed:
            self._armed = True
            self.setText(self._confirm_text)
            self._timer.start()
            return
        self.disarm()
        self.confirmed.emit()
