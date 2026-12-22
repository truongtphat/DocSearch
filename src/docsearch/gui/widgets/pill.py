"""Status pills: a short label in a tone (neutral, success, warning, danger) (M14-T04, plan 4.2).

The tone is the ``tone`` dynamic property; the colours are in the stylesheet. The minimum height
follows the font, so a larger font or a stacked diacritic is never cut off (never under 24 px).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from PySide6.QtCore import QEvent, QRectF, Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from docsearch.gui.theme.apply import qcolor
from docsearch.gui.theme.tokens import Tokens, active_tokens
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
        # As tall as its text needs (its size hint), never stretched by the row it sits in.
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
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


def _tone_colour(tokens: Tokens, tone: Tone) -> str:
    """The colour of a tone's dot, from the active tokens; the neutral dot is the muted text."""
    colours = {
        Tone.SUCCESS: tokens.success,
        Tone.WARNING: tokens.warning,
        Tone.DANGER: tokens.danger,
        Tone.NEUTRAL: tokens.muted,
    }
    return colours[tone]


class StatusDot(StatusPill):
    """A round status dot of the footer (M14-T20): a disc in the tone colour, centred vertically.

    The widget keeps the pill's height, so the footer row keeps its size, but it draws only the
    disc, ``dot_diameter_px`` wide and high. No stylesheet paints the widget itself.
    """

    def __init__(self, tone: Tone = Tone.NEUTRAL, parent: QWidget | None = None) -> None:
        super().__init__("", tone, parent)
        set_properties(self, {"role": "dot"})
        self.setFixedWidth(active_tokens().dot_diameter_px)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        tokens = active_tokens()
        diameter = float(tokens.dot_diameter_px)
        left = (self.width() - diameter) / 2
        top = (self.height() - diameter) / 2
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qcolor(_tone_colour(tokens, self.tone)))
        painter.drawEllipse(QRectF(left, top, diameter, diameter))
        painter.end()
