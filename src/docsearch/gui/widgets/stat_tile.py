"""A number tile for the Overview (M8-T03, restyled M14-T14): label, big number and caption.

The tile is a plain card: white (or dark) background, a 1 px border, a muted label, the number in
the text colour and a muted caption. A 4 px accent bar on the left takes the colour of the
tile's gradient start; there is no gradient fill. Painted with ``QPainter`` from the theme tokens.
A left click emits ``clicked``. Texts are given by the caller; the tile only formats the number
with :func:`format_count`.
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFont, QMouseEvent, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from docsearch.gui.theme import TOKENS, Gradient, qcolor
from docsearch.gui.widgets.card import format_count

MIN_WIDTH_PX = 200
MIN_HEIGHT_PX = 96
CAPTION_SIZE_DELTA_PT = -1
ACCENT_WIDTH_PX = 4
BORDER_WIDTH_PX = 1


class StatTile(QWidget):
    """One number with its label and an optional caption, on a plain card with an accent bar."""

    clicked = Signal()

    def __init__(self, gradient: Gradient, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._gradient = gradient
        self._label = ""
        self._value = 0
        self._caption = ""
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt name
        return QSize(MIN_WIDTH_PX, MIN_HEIGHT_PX)

    def set_values(self, label: str, value: int, caption: str = "") -> None:
        """Set the texts and the number shown; the accessible name follows them."""
        self._label = label
        self._value = value
        self._caption = caption
        parts = [label, format_count(value), caption]
        self.setAccessibleName("; ".join(part for part in parts if part))
        self.update()

    def value(self) -> int:
        return self._value

    def label(self) -> str:
        return self._label

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            rect = QRectF(self.rect())
            self._paint_background(painter, rect)
            self._paint_texts(painter, rect)
        finally:
            painter.end()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt name
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def _paint_background(self, painter: QPainter, rect: QRectF) -> None:
        half = BORDER_WIDTH_PX / 2
        inset = rect.adjusted(half, half, -half, -half)
        painter.setPen(QPen(qcolor(TOKENS.border), BORDER_WIDTH_PX))
        painter.setBrush(qcolor(TOKENS.card))
        painter.drawRoundedRect(inset, TOKENS.radius, TOKENS.radius)
        # The bar follows the rounded corners of the card.
        outline = QPainterPath()
        outline.addRoundedRect(rect, TOKENS.radius, TOKENS.radius)
        accent = QPainterPath()
        accent.addRect(QRectF(rect.left(), rect.top(), ACCENT_WIDTH_PX, rect.height()))
        painter.fillPath(outline.intersected(accent), qcolor(self._gradient.start))

    def _paint_texts(self, painter: QPainter, rect: QRectF) -> None:
        inner = rect.adjusted(TOKENS.padding, TOKENS.padding, -TOKENS.padding, -TOKENS.padding)
        inner.setLeft(inner.left() + ACCENT_WIDTH_PX)
        height = inner.height()
        label_rect = QRectF(inner.left(), inner.top(), inner.width(), height * 0.25)
        number_rect = QRectF(inner.left(), inner.top() + height * 0.25, inner.width(), height * 0.5)
        caption_rect = QRectF(
            inner.left(), inner.top() + height * 0.75, inner.width(), height * 0.25
        )
        painter.setPen(qcolor(TOKENS.muted))
        painter.setFont(QFont(TOKENS.font_family, TOKENS.font_size_pt))
        self._draw(painter, label_rect, Qt.AlignmentFlag.AlignTop, self._label)
        number_font = QFont(TOKENS.font_family, TOKENS.tile_number_size_pt)
        number_font.setBold(True)
        painter.setPen(qcolor(TOKENS.text))
        painter.setFont(number_font)
        self._draw(painter, number_rect, Qt.AlignmentFlag.AlignVCenter, format_count(self._value))
        painter.setPen(qcolor(TOKENS.muted))
        painter.setFont(QFont(TOKENS.font_family, TOKENS.font_size_pt + CAPTION_SIZE_DELTA_PT))
        self._draw(painter, caption_rect, Qt.AlignmentFlag.AlignBottom, self._caption)

    @staticmethod
    def _draw(painter: QPainter, rect: QRectF, vertical: Qt.AlignmentFlag, text: str) -> None:
        if not text:
            return
        flags = Qt.AlignmentFlag.AlignLeft | vertical
        painter.drawText(rect, flags, text)
