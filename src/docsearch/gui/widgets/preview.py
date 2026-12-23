"""Preview widget of the desktop app (M5-T04): the page image with highlights, or the text.

The widget draws the state of ``PreviewViewModel`` and nothing else. A page image is a
``QGraphicsPixmapItem`` with one rectangle per highlight; highlights are page fractions, so they
scale with the zoom. The page view lives in :mod:`page_view`, the mark colours in
:mod:`preview_marks`, and the toolbar above the page (file, page and match groups, the actions) in
:mod:`docsearch.gui.views.preview_toolbar` (M14-T11). A Word unit is shown as plain text with the
matches as extra selections. F3 and Shift+F3 move to the next and previous match. Every visible
string comes from the catalog.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, QRectF, Qt
from PySide6.QtGui import (
    QImage,
    QKeyEvent,
    QKeySequence,
    QPixmap,
    QShortcut,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QGraphicsPixmapItem,
    QGraphicsRectItem,
    QGraphicsScene,
    QLabel,
    QPlainTextEdit,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.views.preview_toolbar import PreviewToolbar
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.gui.widgets.page_view import ZOOM_STEP, PageView
from docsearch.gui.widgets.preview_marks import (
    add_rect,
    kind_at,
    mark_brush,
    mark_colours,
    mark_format,
    mark_pen,
)
from docsearch.services.preview import PagePreview


def __getattr__(name: str) -> tuple[int, int, int, int]:
    """``HIGHLIGHT_RGBA`` and ``CURRENT_RGBA`` for old imports: the active theme's value."""
    if name == "HIGHLIGHT_RGBA":
        return TOKENS.highlight_rgba
    if name == "CURRENT_RGBA":
        return TOKENS.current_rgba
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["PAGE_VIEW", "TEXT_VIEW", "ZOOM_STEP", "PageView", "PreviewWidget"]

PAGE_VIEW = 0
TEXT_VIEW = 1
_ENTER_KEYS: frozenset[int] = frozenset({Qt.Key.Key_Return.value, Qt.Key.Key_Enter.value})


def _set_line(label: QLabel, text: str) -> None:
    """Set a message line; an empty line is hidden, so it takes no height (M14-T20)."""
    label.setText(text)
    label.setVisible(bool(text))


class PreviewWidget(QWidget):
    """The toolbar, the message lines, and the page or text of the preview."""

    def __init__(
        self,
        view_model: PreviewViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        actions: ActionsViewModel | None = None,
    ) -> None:
        super().__init__(parent)
        self._vm = view_model
        self._catalog = catalog
        self._scene = QGraphicsScene(self)
        self._pixmap: QGraphicsPixmapItem | None = None
        self._rects: list[QGraphicsRectItem] = []
        self._shown: PagePreview | None = None
        self._build(actions)
        self._unsubscribe = view_model.subscribe(self._redraw)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._redraw()

    def dispose(self) -> None:
        """Stop listening to the view model; called when the window closes."""
        self._unsubscribe()
        self._toolbar.dispose()

    # --- building --------------------------------------------------------------------------
    def _build(self, actions: ActionsViewModel | None) -> None:
        self._toolbar = PreviewToolbar(
            self._vm, self._catalog, actions, toast_host=self, parent=self
        )
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._note = QLabel(self)
        self._note.setWordWrap(True)
        self._note.setProperty("role", "muted")
        self._page = PageView(self._scene, self)
        self._vm.use_view_width(self._page.device_width)
        self._text = QPlainTextEdit(self)
        self._text.setReadOnly(True)
        self._stack = QStackedWidget(self)
        self._stack.addWidget(self._page)
        self._stack.addWidget(self._text)
        layout = QVBoxLayout(self)
        layout.addWidget(self._toolbar)
        layout.addWidget(self._message)
        layout.addWidget(self._note)
        layout.addWidget(self._stack, 1)
        self._shortcuts = [
            _shortcut(QKeySequence(Qt.Key.Key_F3), self, self._vm.next_match),
            _shortcut(
                QKeySequence(Qt.Modifier.SHIFT | Qt.Key.Key_F3), self, self._vm.previous_match
            ),
        ]
        self._page.installEventFilter(self)
        self._text.installEventFilter(self)

    def focus_chain(self) -> tuple[QWidget, ...]:
        """The preview's Tab stops: the toolbar buttons, then the page and text views."""
        return (*self._toolbar.findChildren(ActionButton), self._page, self._text)

    def eventFilter(  # noqa: N802 - Qt name
        self, watched: QObject, event: QEvent
    ) -> bool:
        """Enter in the page or the text is the next match, Shift+Enter the previous one."""
        if (
            event.type() == QEvent.Type.KeyPress
            and isinstance(event, QKeyEvent)
            and event.key() in _ENTER_KEYS
        ):
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self._vm.previous_match()
            else:
                self._vm.next_match()
            return True
        return super().eventFilter(watched, event)

    def _t(self, key: str, **params: object) -> str:
        return self._catalog.t(key, **params)

    def _apply_texts(self) -> None:
        self._redraw()

    # --- drawing ---------------------------------------------------------------------------
    def highlight_items(self) -> tuple[QGraphicsRectItem, ...]:
        """The highlight rectangles on the page image, in match order (for tests and focus)."""
        return tuple(self._rects)

    def _redraw(self) -> None:
        current = self._vm.current
        _set_line(self._message, self._message_text())
        _set_line(self._note, self._note_text())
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
            self._paint_highlights(current)
        else:
            self._paint_text_matches(current)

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
        self._rects = [add_rect(self._scene, box, width, height) for box in preview.highlights]
        self._scene.setSceneRect(QRectF(0, 0, width, height))
        self._page.show_width(width)

    def _paint_highlights(self, preview: PagePreview) -> None:
        current = self._vm.highlight_index
        for index, item in enumerate(self._rects):
            style = mark_colours(kind_at(preview.highlight_kinds, index), index == current)
            item.setBrush(mark_brush(style))
            item.setPen(mark_pen(style))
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
            style = mark_colours(kind_at(preview.span_kinds, index), index == current)
            selection.format = mark_format(style)
            selections.append(selection)
        self._text.setExtraSelections(selections)
        if 0 <= current < len(selections):
            self._text.setTextCursor(selections[current].cursor)
            self._text.centerCursor()


def _shortcut(key: QKeySequence, parent: QWidget, action: Callable[[], None]) -> QShortcut:
    shortcut = QShortcut(key, parent)
    shortcut.activated.connect(action)
    return shortcut
