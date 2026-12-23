"""The scene view of the preview page (M5-T04, moved out of ``preview.py`` in M14-T11).

The view fits a fresh page to its width and zooms with Ctrl+wheel; a plain wheel scrolls. It knows
nothing about matches: :mod:`docsearch.gui.widgets.preview` puts the page and its marks in the
scene.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QResizeEvent, QWheelEvent
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QWidget

from docsearch.gui.theme import TOKENS, qcolor

ZOOM_STEP: Final = 1.15


class PageView(QGraphicsView):
    """Scene view that fits the page to its width and zooms with Ctrl+wheel."""

    def __init__(self, scene: QGraphicsScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self._fit = True
        self._image_width = 0.0
        self.setBackgroundBrush(qcolor(TOKENS.page))
        # Without it a page that is not shown at its own size loses or doubles rows of pixels.
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

    def device_width(self) -> int:
        """The width for a page in screen pixels: more than its size on a scaled display.

        Room is kept for the scroll bar, which appears only after a long page is shown.
        """
        bar = self.verticalScrollBar()
        width = self.viewport().width() - (0 if bar.isVisible() else bar.sizeHint().width())
        return round(width * self.devicePixelRatioF())

    def show_width(self, width: float) -> None:
        """Remember the page width and fit it to the viewport."""
        self._image_width = width
        self._fit = True
        self._fit_now()

    def wheelEvent(self, event: QWheelEvent) -> None:  # noqa: N802 - Qt name
        """Ctrl+wheel zooms; a plain wheel scrolls the page as usual."""
        if not event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            super().wheelEvent(event)
            return
        self._fit = False
        factor = ZOOM_STEP if event.angleDelta().y() > 0 else 1 / ZOOM_STEP
        self.scale(factor, factor)
        event.accept()

    def resizeEvent(self, event: QResizeEvent) -> None:  # noqa: N802 - Qt name
        """Keep the page fitted to the width while the window size changes."""
        super().resizeEvent(event)
        if self._fit:
            self._fit_now()

    def _fit_now(self) -> None:
        viewport = self.viewport().width()
        if self._image_width <= 0 or viewport <= 0:
            return
        self.resetTransform()
        factor = viewport / self._image_width
        room = self.verticalScrollBar().sizeHint().width() + 1  # kept free by device_width()
        own_size = 1 / self.devicePixelRatioF()
        for even in (own_size, own_size / 2):
            if 0 <= viewport - self._image_width * even <= room:
                factor = even  # whole pixels: a tiny stretch would only blur the text
        self.scale(factor, factor)
