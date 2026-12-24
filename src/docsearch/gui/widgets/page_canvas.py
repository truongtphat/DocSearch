"""The drawing of a preview unit: the page image with its marks, or the text with its matches.

Moved out of :mod:`docsearch.gui.widgets.preview` (M15-T26) so that the Search preview and the
Contracts page pane draw a page the same way. The canvas is a stack of two views: the page
(:class:`PageView`, a scene with one rectangle per highlight) and the text (a read-only editor with
the matches selected). It shows what it is given and holds no rule of its own.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import QRectF
from PySide6.QtGui import QImage, QPixmap, QTextCursor
from PySide6.QtWidgets import (
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QPlainTextEdit,
    QStackedWidget,
    QTextEdit,
    QWidget,
)

from docsearch.gui.widgets.page_view import PageView
from docsearch.gui.widgets.preview_marks import (
    add_rect,
    kind_at,
    mark_brush,
    mark_colours,
    mark_format,
    mark_pen,
)
from docsearch.services.preview import PagePreview

PAGE_VIEW: Final = 0
TEXT_VIEW: Final = 1


def _caret_at(editor: QPlainTextEdit, position: int) -> QTextCursor:
    """A caret at ``position`` with no selection, so no selection colour covers a mark there."""
    cursor = QTextCursor(editor.document())
    cursor.setPosition(position)
    return cursor


class PageCanvas(QStackedWidget):
    """The page image or the text of one preview unit, with its marks painted on it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self._pixmap: QGraphicsPixmapItem | None = None
        self._rects: list[QGraphicsRectItem] = []
        self._shown: PagePreview | None = None
        self._page = PageView(self._scene, self)
        self._text = QPlainTextEdit(self)
        self._text.setReadOnly(True)
        self.addWidget(self._page)
        self.addWidget(self._text)

    @property
    def page(self) -> PageView:
        """The page view: the scene of the page image, fitted to the width."""
        return self._page

    def views(self) -> tuple[QWidget, QWidget]:
        """The page view and the text view, in that order (focus stops and key filters)."""
        return (self._page, self._text)

    def device_width(self) -> int:
        """The width of the page in screen pixels, as :meth:`PageView.device_width` gives it."""
        return self._page.device_width()

    def highlight_items(self) -> tuple[QGraphicsRectItem, ...]:
        """The highlight rectangles on the page image, in match order."""
        return tuple(self._rects)

    def clear(self) -> None:
        """Empty the canvas: no page, no text, no marks."""
        self._shown = None
        self._scene.clear()
        self._pixmap = None
        self._rects = []
        self._text.setPlainText("")
        self._text.setExtraSelections([])

    def show_preview(self, preview: PagePreview, current: int) -> None:
        """Show ``preview`` (reloaded only when it is a new object) and paint its marks.

        ``current`` is the index of the mark that navigation is on; it is drawn stronger.
        """
        if preview is not self._shown:
            self._shown = preview
            if preview.image_png is not None:
                self._show_page(preview)
            else:
                self._show_text(preview)
        if preview.image_png is not None:
            self._paint_highlights(preview, current)
        else:
            self._paint_text_matches(preview, current)

    def _show_page(self, preview: PagePreview) -> None:
        self.setCurrentIndex(PAGE_VIEW)
        self._scene.clear()
        image = QImage()
        image.loadFromData(preview.image_png or b"")
        self._pixmap = self._scene.addPixmap(QPixmap.fromImage(image))
        self._pixmap.setZValue(0)
        width, height = float(image.width()), float(image.height())
        self._rects = [add_rect(self._scene, box, width, height) for box in preview.highlights]
        self._scene.setSceneRect(QRectF(0, 0, width, height))
        self._page.show_width(width)

    def _paint_highlights(self, preview: PagePreview, current: int) -> None:
        for index, item in enumerate(self._rects):
            style = mark_colours(kind_at(preview.highlight_kinds, index), index == current)
            item.setBrush(mark_brush(style))
            item.setPen(mark_pen(style))
        if self._rects:
            self._page.ensureVisible(self._rects[min(current, len(self._rects) - 1)])

    def _show_text(self, preview: PagePreview) -> None:
        self.setCurrentIndex(TEXT_VIEW)
        self._rects = []
        self._text.setPlainText(preview.text or "")

    def _paint_text_matches(self, preview: PagePreview, current: int) -> None:
        """Select every match of the text unit; the current one is drawn stronger and shown."""
        selections: list[QTextEdit.ExtraSelection] = []
        for index, (start, end) in enumerate(preview.text_spans):
            cursor = QTextCursor(self._text.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            selection = QTextEdit.ExtraSelection()
            selection.cursor = cursor
            style = mark_colours(kind_at(preview.span_kinds, index), index == current)
            selection.format = mark_format(style)
            selections.append(selection)
        self._text.setExtraSelections(selections)
        if 0 <= current < len(selections):
            # A caret without a selection: the editor's own selection colour would cover the mark.
            self._text.setTextCursor(_caret_at(self._text, preview.text_spans[current][0]))
            self._text.centerCursor()
