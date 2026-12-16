"""App and tray icons (M5-T09, M10-T09, D-096).

The app icon is the owner's design (a white page with a folded corner and a magnifying glass on a
blue rounded square), scaled from the pictures in ``gui/resources/icons`` (see ``icon_files``) for
every size in :data:`APP_ICON_SIZES`. The tray icons are the app icon at tray size with a filled
status dot in the bottom-right corner. The build makes the programs' ``.ico`` from the same
pictures (scripts/make_app_icon.py).

Needs a ``QGuiApplication``; call these functions after the application exists.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPen, QPixmap

from docsearch.common.errors import DocSearchError
from docsearch.gui.icon_files import APP_ICON_SIZES, icon_source
from docsearch.gui.theme import TOKENS, qcolor
from docsearch.gui.viewmodels.tray_vm import TrayState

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


class IconMissingError(DocSearchError):
    """An app icon picture is missing or cannot be read (a broken install)."""


def app_icon_image(size: int) -> QImage:
    """The app icon at ``size`` x ``size`` pixels, with a transparent background.

    The picture is halved step by step and then scaled to the size, which keeps thin lines
    smooth (one big smooth scale would alias them).
    """
    path = icon_source(size)
    image = QImage(str(path))
    if image.isNull():
        raise IconMissingError(f"icon picture missing or unreadable: {path.name}")
    image = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    while image.width() >= 2 * size:
        image = image.scaled(
            image.width() // 2,
            image.height() // 2,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    if image.width() != size:
        image = image.scaled(
            size,
            size,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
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
