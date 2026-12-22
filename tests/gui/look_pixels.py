"""Pixel helpers shared by the look tests (M14-T20): grab a widget, read colours, count spots."""

from __future__ import annotations

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QFrame, QWidget


def page_host(width: int, height: int) -> QFrame:
    """A frame that paints the page colour (its palette window colour), so corners show it."""
    host = QFrame()
    host.setAutoFillBackground(True)
    host.resize(width, height)
    return host


def image_of(widget: QWidget) -> QImage:
    return widget.grab().toImage().convertToFormat(QImage.Format.Format_RGB32)


def hex_at(image: QImage, x: int, y: int) -> str:
    return image.pixelColor(x, y).name()


def same_colour(colour: str, token: str) -> bool:
    return colour == token.lower()


def spots_of(image: QImage, colour: str) -> list[tuple[int, int]]:
    """Every pixel of ``image`` painted exactly in ``colour`` (a ``#RRGGBB`` token value)."""
    wanted = colour.lower()
    return [
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if hex_at(image, x, y) == wanted
    ]


def off_colour(image: QImage, colour: str, box: tuple[int, int, int, int]) -> int:
    """How many pixels of ``box`` (left, top, right, bottom, exclusive) are not ``colour``."""
    left, top, right, bottom = box
    return sum(
        1
        for y in range(top, bottom)
        for x in range(left, right)
        if not same_colour(hex_at(image, x, y), colour)
    )


def near_spots(image: QImage, colour: str, tolerance: int = 60) -> list[tuple[int, int]]:
    """Every pixel whose red, green and blue are each within ``tolerance`` of ``colour``.

    Edges of a drawn shape are anti-aliased, so a tick or an arrow rarely has pixels of its
    exact colour; the tolerance counts the pixels that are that colour in the picture.
    """
    target = QColor(colour)
    return [
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if _close(image.pixelColor(x, y), target, tolerance)
    ]


def _close(pixel: QColor, target: QColor, tolerance: int) -> bool:
    return (
        abs(pixel.red() - target.red()) <= tolerance
        and abs(pixel.green() - target.green()) <= tolerance
        and abs(pixel.blue() - target.blue()) <= tolerance
    )
