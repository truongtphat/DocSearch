"""The banner at the top of the AI agents section (M14-T17): a shield, two lines and the switch.

Green when access is off ("100 % offline"), amber when it is on. The colours are read from the
active tokens when the banner paints, so a theme change needs no extra rule. The shield is drawn
here, not loaded, so no resource file is needed.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from docsearch.gui.object_names import AGENT_BANNER, AGENT_BANNER_TOGGLE, named
from docsearch.gui.theme import TOKENS

SHIELD_PX: Final = 36
PAD_PX: Final = 14
RADIUS_PX: Final = 10


class AgentBanner(QFrame):
    """A tinted panel with a shield, a title, one line and the turn on/off button."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(AGENT_BANNER)
        self._on = False
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.title = QLabel(self)
        self.title.setProperty("role", "title")
        self.line = QLabel(self)
        self.line.setProperty("role", "muted")
        self.line.setWordWrap(True)
        self.toggle = named(QPushButton(self), AGENT_BANNER_TOGGLE)
        self.toggle.setProperty("primary", True)
        text = QVBoxLayout()
        text.addWidget(self.title)
        text.addWidget(self.line)
        row = QHBoxLayout(self)
        row.setContentsMargins(PAD_PX + SHIELD_PX + PAD_PX, PAD_PX, PAD_PX, PAD_PX)
        row.addLayout(text, 1)
        row.addWidget(self.toggle, 0, Qt.AlignmentFlag.AlignVCenter)

    @property
    def on(self) -> bool:
        """Whether the banner shows the access-on state (amber)."""
        return self._on

    def set_on(self, on: bool) -> None:
        """Show the on state (amber) or the off state (green)."""
        self._on = on
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        """The tinted panel and the shield, in the tokens of the current theme."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fill, edge = (
            (TOKENS.warning_bg, TOKENS.warning_border)
            if self._on
            else (
                TOKENS.success_bg,
                TOKENS.success,
            )
        )
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        painter.setPen(QPen(QColor(edge), 1))
        painter.setBrush(QColor(fill))
        painter.drawRoundedRect(rect, RADIUS_PX, RADIUS_PX)
        shield = TOKENS.warning if self._on else TOKENS.success
        _draw_shield(painter, PAD_PX, PAD_PX + 4, SHIELD_PX, shield)
        painter.end()
        super().paintEvent(event)


def _draw_shield(painter: QPainter, left: float, top: float, size: float, colour: str) -> None:
    """A shield outline with a check mark, ``size`` pixels wide."""
    width = size * 0.8
    x = left + (size - width) / 2
    path = QPainterPath(QPointF(x, top))
    path.lineTo(x + width, top + size * 0.15)
    path.lineTo(x + width, top + size * 0.5)
    path.quadTo(x + width, top + size * 0.85, x + width / 2, top + size)
    path.quadTo(x, top + size * 0.85, x, top + size * 0.5)
    path.lineTo(x, top + size * 0.15)
    path.closeSubpath()
    painter.setPen(QPen(QColor(colour), 2))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)
    check = QPainterPath(QPointF(x + width * 0.28, top + size * 0.5))
    check.lineTo(x + width * 0.45, top + size * 0.68)
    check.lineTo(x + width * 0.74, top + size * 0.36)
    painter.drawPath(check)
