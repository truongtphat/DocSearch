"""Status pills: a short label in a tone (neutral, success, warning, danger) (M14-T04, plan 4.2).

The tone is the ``tone`` dynamic property; the colours are in the stylesheet. The minimum height
follows the font, so a larger font or a stacked diacritic is never cut off (never under 24 px).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import QLabel, QWidget

from docsearch.gui.widgets.polish import set_properties

MIN_PILL_HEIGHT_PX: Final = 24
VERTICAL_PADDING_PX: Final = 8


class Tone(StrEnum):
    """The colour family of a pill; ``NEUTRAL`` has no rule of its own."""

    NEUTRAL = "neutral"
    SUCCESS = "success"
    WARNING = "warning"
    DANGER = "danger"


class StatusPill(QLabel):
    """A pill-shaped label, styled with ``role="pill"`` and the ``tone`` property."""

    def __init__(
        self, text: str = "", tone: Tone = Tone.NEUTRAL, parent: QWidget | None = None
    ) -> None:
        super().__init__(text, parent)
        set_properties(self, {"role": "pill"})
        self._tone = tone
        self.set_tone(tone)
        self._update_min_height()

    @property
    def tone(self) -> Tone:
        """The current tone."""
        return self._tone

    def set_tone(self, tone: Tone) -> None:
        """Show the pill in ``tone``."""
        self._tone = tone
        set_properties(self, {"tone": tone.value})

    def set_text(self, text: str) -> None:
        """Replace the text of the pill."""
        self.setText(text)

    def changeEvent(self, event: QEvent) -> None:  # noqa: N802 - Qt name
        super().changeEvent(event)
        if event.type() == QEvent.Type.FontChange:
            self._update_min_height()

    def _update_min_height(self) -> None:
        height = self.fontMetrics().height() + VERTICAL_PADDING_PX
        self.setMinimumHeight(max(MIN_PILL_HEIGHT_PX, height))
