"""Preview widget of the desktop app (M5-T04): the page image with highlights, or the text.

The widget draws the state of ``PreviewViewModel`` and nothing else: its message lines, its
toolbar, its shortcuts. The page image and the text with their marks are drawn by
:mod:`docsearch.gui.widgets.page_canvas` (M15-T26, moved out of this module), the page view lives
in :mod:`page_view`, the mark colours in :mod:`preview_marks`, and the toolbar above the page (file,
page and match groups, the actions) in :mod:`docsearch.gui.views.preview_toolbar` (M14-T11). A Word
unit is shown as plain text with the matches as extra selections. F3 and Shift+F3 move to the next
and previous match. Every visible string comes from the catalog.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QKeyEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import QGraphicsRectItem, QLabel, QVBoxLayout, QWidget

from docsearch.gui.actions import ActionsViewModel
from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.views.preview_toolbar import PreviewToolbar
from docsearch.gui.widgets.buttons import ActionButton
from docsearch.gui.widgets.page_canvas import PAGE_VIEW, TEXT_VIEW, PageCanvas
from docsearch.gui.widgets.page_view import ZOOM_STEP, PageView


def __getattr__(name: str) -> tuple[int, int, int, int]:
    """``HIGHLIGHT_RGBA`` and ``CURRENT_RGBA`` for old imports: the active theme's value."""
    if name == "HIGHLIGHT_RGBA":
        return TOKENS.highlight_rgba
    if name == "CURRENT_RGBA":
        return TOKENS.current_rgba
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = ["PAGE_VIEW", "TEXT_VIEW", "ZOOM_STEP", "PageView", "PreviewWidget"]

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
        self._canvas = PageCanvas(self)
        self._page = self._canvas.page
        self._vm.use_view_width(self._canvas.device_width)
        layout = QVBoxLayout(self)
        layout.addWidget(self._toolbar)
        layout.addWidget(self._message)
        layout.addWidget(self._note)
        layout.addWidget(self._canvas, 1)
        self._shortcuts = [
            _shortcut(QKeySequence(Qt.Key.Key_F3), self, self._vm.next_match),
            _shortcut(
                QKeySequence(Qt.Modifier.SHIFT | Qt.Key.Key_F3), self, self._vm.previous_match
            ),
        ]
        for view in self._canvas.views():
            view.installEventFilter(self)

    def focus_chain(self) -> tuple[QWidget, ...]:
        """The preview's Tab stops: the toolbar buttons, then the page and text views."""
        return (*self._toolbar.findChildren(ActionButton), *self._canvas.views())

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
        return self._canvas.highlight_items()

    def _redraw(self) -> None:
        current = self._vm.current
        _set_line(self._message, self._message_text())
        _set_line(self._note, self._note_text())
        if current is None:
            self._canvas.clear()
            return
        self._canvas.show_preview(current, self._vm.highlight_index)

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


def _shortcut(key: QKeySequence, parent: QWidget, action: Callable[[], None]) -> QShortcut:
    shortcut = QShortcut(key, parent)
    shortcut.activated.connect(action)
    return shortcut
