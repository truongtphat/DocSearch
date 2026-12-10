"""Icons drawn at run time, no binary assets (M5-T09, M10-T09).

The app icon (a white page with a folded corner and a magnifying glass on a blue rounded square)
is drawn for every size in :data:`APP_ICON_SIZES`. The tray icons are the app icon at tray size
with a filled status dot in the bottom-right corner. The build turns the same drawing into the
multi-size ``.ico`` (scripts/make_app_icon.py).

Needs a ``QGuiApplication``; call these functions after the application exists.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPen, QPixmap, QPolygonF

from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.viewmodels.tray_vm import TrayState

APP_ICON_SIZES: tuple[int, ...] = (16, 20, 24, 32, 40, 48, 64, 128, 256)
# The text lines of the page are drawn only from this size up; smaller icons stay readable.
TEXT_LINES_MIN_SIZE = 32
ICON_SIZE = 32
# Status dot of the tray icon: centre, radius and white ring width.
DOT_CENTRE: tuple[int, int] = (ICON_SIZE - 8, ICON_SIZE - 8)
DOT_RADIUS = 7.0
DOT_RING_WIDTH = 2.0
COLOURS: dict[TrayState, str] = {
    TrayState.IDLE: TOKENS.tray_idle,
    TrayState.WORKING: TOKENS.tray_working,
    TrayState.PAUSED: TOKENS.tray_paused,
    TrayState.PROBLEM: TOKENS.tray_problem,
}


def app_icon_image(size: int) -> QImage:
    """The app icon drawn at ``size`` x ``size`` pixels, with a transparent background."""
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    painter = QPainter(image)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        _draw_background(painter, size)
        _draw_page(painter, size)
        if size >= TEXT_LINES_MIN_SIZE:
            _draw_text_lines(painter, size)
        _draw_magnifier(painter, size)
    finally:
        painter.end()
    return image


def app_icon() -> QIcon:
    """A window or program icon with one picture per size in :data:`APP_ICON_SIZES`."""
    icon = QIcon()
    for size in APP_ICON_SIZES:
        icon.addPixmap(QPixmap.fromImage(app_icon_image(size)))
    return icon


def state_icon(state: TrayState) -> QIcon:
    """The app icon with a dot in the colour of ``state`` in the bottom-right corner."""
    pixmap = QPixmap.fromImage(app_icon_image(ICON_SIZE))
    _draw_status_dot(pixmap, COLOURS[state])
    return QIcon(pixmap)


def state_icons() -> dict[TrayState, QIcon]:
    """The icon of every tray state, built once for the tray to switch between."""
    return {state: state_icon(state) for state in TrayState}


def _draw_background(painter: QPainter, size: int) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(qcolor(TOKENS.icon_background))
    radius = 0.22 * size
    painter.drawRoundedRect(QRectF(0.0, 0.0, size, size), radius, radius)


def _draw_page(painter: QPainter, size: int) -> None:
    """A white page whose top-right corner is folded: the body, then the fold triangle."""
    left, right = 0.22 * size, 0.68 * size
    top, bottom = 0.16 * size, 0.84 * size
    fold = 0.16 * size
    body = [(left, top), (right - fold, top), (right, top + fold), (right, bottom), (left, bottom)]
    fold_flap = [(right - fold, top), (right - fold, top + fold), (right, top + fold)]
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(qcolor(TOKENS.icon_page))
    painter.drawPolygon(_polygon(body))
    painter.setBrush(qcolor(TOKENS.icon_page_fold))
    painter.drawPolygon(_polygon(fold_flap))


def _polygon(points: list[tuple[float, float]]) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in points])


def _draw_text_lines(painter: QPainter, size: int) -> None:
    """Three bars standing for text on the page."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(qcolor(TOKENS.icon_lines))
    height = max(1.0, 0.04 * size)
    for top, width in ((0.36, 0.30), (0.46, 0.24), (0.56, 0.18)):
        painter.drawRect(QRectF(0.28 * size, top * size, width * size, height))


def _draw_magnifier(painter: QPainter, size: int) -> None:
    """The handle, then the white lens with its dark ring, so the lens covers the handle's start."""
    centre = QPointF(0.60 * size, 0.60 * size)
    radius = 0.16 * size
    offset = radius * math.sqrt(0.5)
    handle = QPen(qcolor(TOKENS.icon_lens), max(2.0, 0.09 * size))
    handle.setCapStyle(Qt.PenCapStyle.RoundCap)
    painter.setPen(handle)
    painter.drawLine(
        QPointF(centre.x() + offset, centre.y() + offset),
        QPointF(0.86 * size, 0.86 * size),
    )
    painter.setPen(QPen(qcolor(TOKENS.icon_lens), max(1.5, 0.07 * size)))
    painter.setBrush(qcolor(TOKENS.icon_page))
    painter.drawEllipse(centre, radius, radius)


def _draw_status_dot(pixmap: QPixmap, colour: str) -> None:
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(qcolor(TOKENS.icon_dot_ring), DOT_RING_WIDTH))
        painter.setBrush(qcolor(colour))
        centre = QPointF(DOT_CENTRE[0], DOT_CENTRE[1])
        painter.drawEllipse(centre, DOT_RADIUS, DOT_RADIUS)
    finally:
        painter.end()
