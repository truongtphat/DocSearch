"""A donut chart with a legend (M8-T03): files by type, files by state.

The ring is painted with ``QPainter`` arcs. :func:`slice_spans` is the pure angle helper: it
returns the Qt arc starts and spans (1/16 degree, clockwise = negative) and is tested directly.
Colours cycle through ``TOKENS.chart``; an empty or all-zero chart is a grey ring.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QFont, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.widgets.card import format_count

FULL_CIRCLE = 360 * 16
START_ANGLE = 90 * 16
RING_RATIO = 0.22
DONUT_WIDTH_RATIO = 0.45
DOT_PX = 10
DOT_GAP_PX = 8
ROW_MAX_PX = 26
COUNT_WIDTH_PX = 90
MIN_SIZE = QSize(240, 140)


@dataclass(frozen=True, slots=True)
class Slice:
    """One labelled count: a legend row and one arc of the donut (or one bar)."""

    label: str
    value: int


def slice_spans(values: Sequence[int]) -> list[tuple[int, int]]:
    """``(start, span)`` per value, in Qt 1/16-degree units, from 12 o'clock, clockwise.

    Spans are negative (clockwise) and sum to ``-5760`` when the total is above zero; a zero or
    negative value takes no arc. The rounding remainder goes to the last non-zero value. When the
    total is zero, every entry is ``(START_ANGLE, 0)``: no arc at all.
    """
    weights = [max(0, value) for value in values]
    total = sum(weights)
    if total == 0:
        return [(START_ANGLE, 0) for _ in weights]
    magnitudes = [weight * FULL_CIRCLE // total for weight in weights]
    last = max(index for index, weight in enumerate(weights) if weight > 0)
    magnitudes[last] += FULL_CIRCLE - sum(magnitudes)
    spans: list[tuple[int, int]] = []
    start = START_ANGLE
    for magnitude in magnitudes:
        spans.append((start, -magnitude))
        start -= magnitude
    return spans


def _describe(slices: Sequence[Slice]) -> str:
    return "; ".join(f"{item.label} {format_count(item.value)}" for item in slices)


class DonutChart(QWidget):
    """Donut on the left, legend (dot, label, count) on the right."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._slices: tuple[Slice, ...] = ()
        self._caption = ""
        self.setMinimumSize(MIN_SIZE)

    def set_data(self, slices: Sequence[Slice], centre_caption: str = "") -> None:
        """Show ``slices``; ``centre_caption`` is written under the total in the donut."""
        self._slices = tuple(slices)
        self._caption = centre_caption
        self.setAccessibleName(_describe(self._slices))
        self.update()

    def total(self) -> int:
        return sum(item.value for item in self._slices)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802 - Qt name
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            ring = self._ring_rect()
            width = self._ring_width(ring)
            self._paint_ring(painter, ring, width)
            self._paint_centre(painter, ring)
            self._paint_legend(painter, ring)
        finally:
            painter.end()

    def _ring_rect(self) -> QRectF:
        """The square that holds the donut, left-aligned and vertically centred."""
        side = min(self.height() - 2 * TOKENS.padding, self.width() * DONUT_WIDTH_RATIO)
        side = max(side, 0.0)
        top = (self.height() - side) / 2
        return QRectF(TOKENS.padding, top, side, side)

    @staticmethod
    def _ring_width(ring: QRectF) -> float:
        return ring.width() * RING_RATIO

    def _paint_ring(self, painter: QPainter, ring: QRectF, width: float) -> None:
        if ring.width() <= 0:
            return
        arc_rect = ring.adjusted(width / 2, width / 2, -width / 2, -width / 2)
        if self.total() == 0:
            self._stroke(painter, arc_rect, width, TOKENS.border, (START_ANGLE, -FULL_CIRCLE))
            return
        values = [item.value for item in self._slices]
        spans = slice_spans(values)
        for index, (start, span) in enumerate(spans):
            if span == 0:
                continue
            colour = TOKENS.chart[index % len(TOKENS.chart)]
            self._stroke(painter, arc_rect, width, colour, (start, span))

    @staticmethod
    def _stroke(
        painter: QPainter, rect: QRectF, width: float, colour: str, arc: tuple[int, int]
    ) -> None:
        pen = QPen(qcolor(colour), width)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        painter.setPen(pen)
        painter.drawArc(rect, arc[0], arc[1])

    def _paint_centre(self, painter: QPainter, ring: QRectF) -> None:
        if ring.width() <= 0:
            return
        number_rect = QRectF(
            ring.left(), ring.top() + ring.height() * 0.25, ring.width(), ring.height() * 0.3
        )
        caption_rect = QRectF(
            ring.left(), ring.top() + ring.height() * 0.55, ring.width(), ring.height() * 0.2
        )
        number_font = QFont(TOKENS.font_family, TOKENS.title_size_pt)
        number_font.setBold(True)
        painter.setFont(number_font)
        painter.setPen(qcolor(TOKENS.text))
        painter.drawText(number_rect, Qt.AlignmentFlag.AlignCenter, format_count(self.total()))
        if self._caption:
            painter.setFont(QFont(TOKENS.font_family, TOKENS.font_size_pt))
            painter.setPen(qcolor(TOKENS.muted))
            painter.drawText(caption_rect, Qt.AlignmentFlag.AlignCenter, self._caption)

    def _paint_legend(self, painter: QPainter, ring: QRectF) -> None:
        if not self._slices:
            return
        left = ring.right() + TOKENS.gap
        row_height = min(
            float(ROW_MAX_PX), (self.height() - 2 * TOKENS.padding) / len(self._slices)
        )
        top = (self.height() - row_height * len(self._slices)) / 2
        painter.setFont(QFont(TOKENS.font_family, TOKENS.font_size_pt))
        for index, item in enumerate(self._slices):
            row_top = top + index * row_height
            colour = TOKENS.chart[index % len(TOKENS.chart)]
            row = QRectF(left, row_top, self.width() - left - TOKENS.padding, row_height)
            self._legend_row(painter, item, colour, row)

    def _legend_row(self, painter: QPainter, item: Slice, colour: str, row: QRectF) -> None:
        dot_centre = QPointF(row.left() + DOT_PX / 2, row.top() + row.height() / 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qcolor(colour))
        painter.drawEllipse(dot_centre, DOT_PX / 2, DOT_PX / 2)
        label_left = row.left() + DOT_PX + DOT_GAP_PX
        label_rect = QRectF(
            label_left, row.top(), row.right() - COUNT_WIDTH_PX - label_left, row.height()
        )
        count_rect = QRectF(row.right() - COUNT_WIDTH_PX, row.top(), COUNT_WIDTH_PX, row.height())
        painter.setPen(qcolor(TOKENS.text))
        align_left = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft
        align_right = Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight
        painter.drawText(label_rect, align_left, item.label)
        painter.drawText(count_rect, align_right, format_count(item.value))
