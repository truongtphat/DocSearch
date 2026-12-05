"""A horizontal bar chart (M8-T03): one row per item, label left, value at the bar end.

Bars are rounded, coloured from ``TOKENS.chart`` in order, and as long as their value compared
with the largest value. The widget has no text of its own: the caller passes ``empty_text`` for
the empty state (drawn muted, centred) and the labels come from the data.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFont, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.card import format_count
from docsearch.gui.widgets.donut_chart import Slice

MIN_SIZE = QSize(240, 96)
ROW_MAX_PX = 30
BAR_MAX_PX = 16
VALUE_WIDTH_PX = 90
LABEL_SHARE = 0.4
GAP_PX = 8


def bar_lengths(values: Sequence[int], width: int) -> list[int]:
    """Bar lengths in pixels: ``width`` for the largest value, proportional for the rest.

    All zero (or no values) gives zero-length bars.
    """
    peak = max((max(0, value) for value in values), default=0)
    if peak == 0:
        return [0 for _ in values]
    return [max(0, value) * width // peak for value in values]


def _describe(bars: Sequence[Slice]) -> str:
    return "; ".join(f"{item.label} {format_count(item.value)}" for item in bars)


class BarChart(QWidget):
    """Horizontal bars, one row per item; an empty chart shows only the caller's text."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._bars: tuple[Slice, ...] = ()
        self._empty_text = ""
        self.setMinimumSize(MIN_SIZE)

    def set_data(self, bars: Sequence[Slice], empty_text: str = "") -> None:
        """Show ``bars``; ``empty_text`` (from the caller) is shown when there are none."""
        self._bars = tuple(bars)
        self._empty_text = empty_text
        self.setAccessibleName(_describe(self._bars))
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setFont(QFont(TOKENS.font_family, TOKENS.font_size_pt))
            if not self._bars:
                self._paint_empty(painter)
            else:
                self._paint_rows(painter)
        finally:
            painter.end()

    def _paint_empty(self, painter: QPainter) -> None:
        if not self._empty_text:
            return
        painter.setPen(qcolor(TOKENS.muted))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._empty_text)

    def _paint_rows(self, painter: QPainter) -> None:
        inner = QRectF(self.rect()).adjusted(
            TOKENS.padding, TOKENS.padding, -TOKENS.padding, -TOKENS.padding
        )
        row_height = min(float(ROW_MAX_PX), inner.height() / len(self._bars))
        label_width = self._label_width(painter, inner.width())
        bar_left = inner.left() + label_width + GAP_PX
        bar_space = inner.right() - VALUE_WIDTH_PX - GAP_PX - bar_left
        lengths = bar_lengths([item.value for item in self._bars], max(0, int(bar_space)))
        for index, (item, length) in enumerate(zip(self._bars, lengths, strict=True)):
            top = inner.top() + index * row_height
            self._paint_row(painter, item, index, length, (inner.left(), bar_left, top, row_height))

    def _label_width(self, painter: QPainter, available: float) -> float:
        """The label column: as wide as the longest label, at most ``LABEL_SHARE`` of the row."""
        metrics = painter.fontMetrics()
        widest = max(metrics.horizontalAdvance(item.label) for item in self._bars)
        return min(float(widest + GAP_PX), available * LABEL_SHARE)

    def _paint_row(
        self,
        painter: QPainter,
        item: Slice,
        index: int,
        length: int,
        geometry: tuple[float, float, float, float],
    ) -> None:
        label_left, bar_left, top, row_height = geometry
        bar_height = min(float(BAR_MAX_PX), row_height * 0.6)
        bar_top = top + (row_height - bar_height) / 2
        painter.setPen(qcolor(TOKENS.text))
        label_rect = QRectF(label_left, top, bar_left - label_left - GAP_PX, row_height)
        painter.drawText(
            label_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, item.label
        )
        if length > 0:
            colour = TOKENS.chart[index % len(TOKENS.chart)]
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qcolor(colour))
            radius = bar_height / 2
            painter.drawRoundedRect(QRectF(bar_left, bar_top, length, bar_height), radius, radius)
        value_rect = QRectF(bar_left + length + GAP_PX, top, VALUE_WIDTH_PX, row_height)
        painter.setPen(qcolor(TOKENS.text))
        painter.drawText(
            value_rect,
            Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
            format_count(item.value),
        )
