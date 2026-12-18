"""Preview widget of the desktop app (M5-T04): the page image with highlights, or the text.

The widget draws the state of ``PreviewViewModel`` and nothing else. A page image is a
``QGraphicsPixmapItem`` with one semi-transparent rectangle per highlight; highlights are page
fractions, so they scale with the zoom. Ctrl+wheel zooms, and a fresh page fits the width. A Word
unit is shown as plain text with the matches as extra selections. F3 and Shift+F3 move to the next
and previous match, as the Next and Previous buttons do. Every visible string comes from the
catalog.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QImage,
    QKeySequence,
    QPen,
    QPixmap,
    QResizeEvent,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QGraphicsView,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from docsearch.domain.preview import Highlight
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS, qcolor, rgba_color
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.services.preview import PagePreview


def __getattr__(name: str) -> tuple[int, int, int, int]:
    """``HIGHLIGHT_RGBA`` and ``CURRENT_RGBA`` for old imports: the active theme's value."""
    if name == "HIGHLIGHT_RGBA":
        return TOKENS.highlight_rgba
    if name == "CURRENT_RGBA":
        return TOKENS.current_rgba
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


ZOOM_STEP = 1.15
PAGE_VIEW = 0
TEXT_VIEW = 1


def _brush(rgba: tuple[int, int, int, int]) -> QBrush:
    return QBrush(rgba_color(rgba))


class PageView(QGraphicsView):
    """Scene view that fits the page to its width and zooms with Ctrl+wheel."""

    def __init__(self, scene: QGraphicsScene, parent: QWidget | None = None) -> None:
        super().__init__(scene, parent)
        self._fit = True
        self._image_width = 0.0
        self.setBackgroundBrush(qcolor(TOKENS.page))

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
        self.scale(factor, factor)


class PreviewWidget(QWidget):
    """Previous and Next buttons, the position line, and the page or text of the preview."""

    def __init__(
        self, view_model: PreviewViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = view_model
        self._catalog = catalog
        self._scene = QGraphicsScene(self)
        self._pixmap: QGraphicsPixmapItem | None = None
        self._rects: list[QGraphicsRectItem] = []
        self._shown: PagePreview | None = None
        self._build()
        self._unsubscribe = view_model.subscribe(self._redraw)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    def dispose(self) -> None:
        """Stop listening to the view model; called when the window closes."""
        self._unsubscribe()

    # --- building --------------------------------------------------------------------------
    def _build(self) -> None:
        self._previous = QPushButton(self)
        self._next = QPushButton(self)
        self._previous.clicked.connect(self._vm.previous_match)
        self._next.clicked.connect(self._vm.next_match)
        self._position = QLabel(self)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._note = QLabel(self)
        self._note.setWordWrap(True)
        self._note.setProperty("role", "muted")
        self._page = PageView(self._scene, self)
        self._text = QPlainTextEdit(self)
        self._text.setReadOnly(True)
        self._stack = QStackedWidget(self)
        self._stack.addWidget(self._page)
        self._stack.addWidget(self._text)
        buttons = QHBoxLayout()
        for widget in (self._previous, self._next, self._position):
            buttons.addWidget(widget)
        buttons.addStretch(1)
        layout = QVBoxLayout(self)
        layout.addLayout(buttons)
        layout.addWidget(self._message)
        layout.addWidget(self._note)
        layout.addWidget(self._stack, 1)
        self._shortcuts = [
            _shortcut(QKeySequence(Qt.Key.Key_F3), self, self._vm.next_match),
            _shortcut(
                QKeySequence(Qt.Modifier.SHIFT | Qt.Key.Key_F3), self, self._vm.previous_match
            ),
        ]

    def _t(self, key: str, **params: object) -> str:
        return self._catalog.t(key, **params)

    def _apply_texts(self) -> None:
        self._previous.setText(self._t("preview.prev"))
        self._next.setText(self._t("preview.next"))
        self._redraw()

    # --- drawing ---------------------------------------------------------------------------
    def highlight_items(self) -> tuple[QGraphicsRectItem, ...]:
        """The highlight rectangles on the page image, in match order (for tests and focus)."""
        return tuple(self._rects)

    def _redraw(self) -> None:
        current = self._vm.current
        self._redraw_buttons()
        self._position.setText(self._position_text())
        self._message.setText(self._message_text())
        self._note.setText(self._note_text())
        if current is None:
            self._clear_page()
            return
        if current is not self._shown:
            self._shown = current
            if current.image_png is not None:
                self._show_page(current)
            else:
                self._show_text(current)
        if current.image_png is not None:
            self._paint_highlights()
        else:
            self._paint_text_matches(current)

    def _redraw_buttons(self) -> None:
        enabled = self._vm.current is not None and not self._vm.busy
        self._previous.setEnabled(enabled)
        self._next.setEnabled(enabled)

    def _position_text(self) -> str:
        if self._vm.current is None:
            return ""
        layout_page = self._vm.current.layout_page
        if layout_page is not None:
            pages = self._vm.current.layout_page_count or layout_page
            return self._t("preview.layout_page", page=layout_page, pages=pages)
        unit, units = self._vm.position
        match, matches = self._vm.highlight
        if matches == 0:
            return self._t("preview.position_no_match", unit=unit, units=units)
        return self._t("preview.position", unit=unit, units=units, match=match, matches=matches)

    def _note_text(self) -> str:
        current = self._vm.current
        if current is not None and current.layout_note:
            return self._t("preview.layout_unavailable")
        return ""

    def _message_text(self) -> str:
        if self._vm.preparing:
            return self._t("preview.preparing_layout")
        if self._vm.busy:
            return self._t("preview.busy")
        if self._vm.error is not None:
            return self._t(self._vm.error)
        if self._vm.current is None:
            return self._t("preview.empty")
        return ""

    def _clear_page(self) -> None:
        self._shown = None
        self._scene.clear()
        self._pixmap = None
        self._rects = []
        self._text.setPlainText("")
        self._text.setExtraSelections([])

    def _show_page(self, preview: PagePreview) -> None:
        self._stack.setCurrentIndex(PAGE_VIEW)
        self._scene.clear()
        image = QImage()
        image.loadFromData(preview.image_png or b"")
        self._pixmap = self._scene.addPixmap(QPixmap.fromImage(image))
        self._pixmap.setZValue(0)
        width, height = float(image.width()), float(image.height())
        self._rects = [_add_rect(self._scene, box, width, height) for box in preview.highlights]
        self._scene.setSceneRect(QRectF(0, 0, width, height))
        self._page.show_width(width)

    def _paint_highlights(self) -> None:
        current = self._vm.highlight_index
        for index, item in enumerate(self._rects):
            rgba = TOKENS.current_rgba if index == current else TOKENS.highlight_rgba
            item.setBrush(_brush(rgba))
        if self._rects:
            self._page.ensureVisible(self._rects[min(current, len(self._rects) - 1)])

    def _show_text(self, preview: PagePreview) -> None:
        self._stack.setCurrentIndex(TEXT_VIEW)
        self._rects = []
        self._text.setPlainText(preview.text or "")

    def _paint_text_matches(self, preview: PagePreview) -> None:
        """Select every match of the text unit; the current one is drawn stronger and shown."""
        current = self._vm.highlight_index
        selections: list[QTextEdit.ExtraSelection] = []
        for index, (start, end) in enumerate(preview.text_spans):
            cursor = QTextCursor(self._text.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            selection = QTextEdit.ExtraSelection()
            selection.cursor = cursor
            selection.format = _highlight_format(index == current)
            selections.append(selection)
        self._text.setExtraSelections(selections)
        if 0 <= current < len(selections):
            self._text.setTextCursor(selections[current].cursor)
            self._text.centerCursor()


def _shortcut(key: QKeySequence, parent: QWidget, action: Callable[[], None]) -> QShortcut:
    shortcut = QShortcut(key, parent)
    shortcut.activated.connect(action)
    return shortcut


def _add_rect(
    scene: QGraphicsScene, box: Highlight, width: float, height: float
) -> QGraphicsRectItem:
    """One highlight rectangle, from page fractions to scene units (pixels of the image)."""
    rect = QRectF(
        box.x0 * width, box.y0 * height, (box.x1 - box.x0) * width, (box.y1 - box.y0) * height
    )
    item = scene.addRect(rect, QPen(Qt.PenStyle.NoPen))
    item.setZValue(1)
    return item


def _highlight_format(current: bool) -> QTextCharFormat:
    fmt = QTextCharFormat()
    fmt.setBackground(_brush(TOKENS.current_rgba if current else TOKENS.highlight_rgba))
    return fmt
