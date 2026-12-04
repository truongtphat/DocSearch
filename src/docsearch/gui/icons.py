"""Tray icons drawn at run time: one coloured circle per tray state (M5-T09). No binary assets.

Needs a ``QGuiApplication``; call :func:`state_icons` after the application exists.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

from docsearch.gui.viewmodels.tray_vm import TrayState

ICON_SIZE = 32
MARGIN = 4
COLOURS: dict[TrayState, str] = {
    TrayState.IDLE: "#2e9e44",
    TrayState.WORKING: "#2b6fd6",
    TrayState.PAUSED: "#8a8f98",
    TrayState.PROBLEM: "#d64545",
}


def state_icon(state: TrayState) -> QIcon:
    """A filled circle in the colour of ``state`` on a transparent square."""
    pixmap = QPixmap(ICON_SIZE, ICON_SIZE)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(COLOURS[state]))
        side = ICON_SIZE - 2 * MARGIN
        painter.drawEllipse(MARGIN, MARGIN, side, side)
    finally:
        painter.end()
    return QIcon(pixmap)


def state_icons() -> dict[TrayState, QIcon]:
    """The icon of every tray state, built once for the tray to switch between."""
    return {state: state_icon(state) for state in TrayState}
