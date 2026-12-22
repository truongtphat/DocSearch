"""The keyboard loop of the Search page (M14-T12), with no mouse.

Enter in the search box focuses the first result: at once when the shown results are current,
otherwise when the search it starts (or the one already running) delivers its results. The wait
ends early when the text is edited or the box loses the focus. Down in the box moves to the list
(:class:`SearchPage`). In the result list, ↑ on the first row and Esc go back to the box, and Enter
opens the hit at its page: a hit row at once, a file row that is already expanded at its first hit.
A collapsed file row keeps Enter's expand (the list handles it). Esc in the box clears the text;
with the box empty it hides the window to the tray. F3 and Shift+F3 are bound by the preview and
work from any of these.

Only the box and the list are watched, so Esc and Enter in dialogs, menus and combo popups are
never taken here. The page passes in its widgets and callbacks; the search is read through the
small :class:`SearchState` protocol.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QLineEdit

from docsearch.domain.models import SearchHit
from docsearch.gui.widgets.result_list import ResultListModel, RowEntry, RowKind
from docsearch.gui.widgets.result_list_view import ResultListView

_ENTER_KEYS: frozenset[int] = frozenset({Qt.Key.Key_Return.value, Qt.Key.Key_Enter.value})
_ESCAPE = Qt.Key.Key_Escape.value
_UP = Qt.Key.Key_Up.value


class SearchState(Protocol):
    """What the keyboard loop reads of the search: its busy, pending and error state."""

    @property
    def busy(self) -> bool: ...

    @property
    def pending(self) -> bool: ...

    @property
    def error(self) -> str | None: ...

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]: ...


class SearchKeys(QObject):
    """Watches the search box and the result list of one Search page."""

    def __init__(
        self,
        parent: QObject,
        *,
        edit: QLineEdit,
        view: ResultListView,
        model: ResultListModel,
        search: SearchState,
        run: Callable[[], None],
        open_hit: Callable[[SearchHit], None],
        hide_window: Callable[[], None],
    ) -> None:
        super().__init__(parent)
        self._edit = edit
        self._view = view
        self._model = model
        self._search = search
        self._run = run
        self._open_hit = open_hit
        self._hide_window = hide_window
        self._awaiting = False
        self._unsubscribe = search.subscribe(self._on_search_changed)
        edit.textChanged.connect(self._cancel_wait)
        edit.installEventFilter(self)
        view.installEventFilter(self)

    def dispose(self) -> None:
        """Stop listening to the search (the page is closing)."""
        self._unsubscribe()

    def eventFilter(  # noqa: N802 - Qt name
        self, watched: QObject, event: QEvent
    ) -> bool:
        """Handle the keys of this loop; every other event goes on as usual."""
        if watched is self._edit and event.type() == QEvent.Type.FocusOut:
            self._awaiting = False
            return False
        if event.type() != QEvent.Type.KeyPress or not isinstance(event, QKeyEvent):
            return False
        if watched is self._edit:
            return self._box_key(event.key())
        if watched is self._view:
            return self._list_key(event.key(), event.modifiers())
        return False

    # --- the box ---------------------------------------------------------------------------
    def _box_key(self, key: int) -> bool:
        if key in _ENTER_KEYS:
            self._start_and_wait()
            return True
        if key == _ESCAPE:
            if self._edit.text():
                self._edit.clear()
            else:
                self._hide_window()
            return True
        return False

    def _start_and_wait(self) -> None:
        """Enter runs the search; the first row gets the focus when its results arrive."""
        # Set before running: a synchronous runner settles the search inside run().
        self._awaiting = True
        self._run()

    def _cancel_wait(self) -> None:
        self._awaiting = False

    def _on_search_changed(self) -> None:
        """Runs after each change of the search: the focus moves once its results are in."""
        if not self._awaiting or self._search.busy or self._search.pending:
            return
        self._awaiting = False
        # The focus moves only if it is still in the box: another control may have taken it.
        if self._search.error is None and self._edit.window().focusWidget() is self._edit:
            self.focus_first_result()

    def focus_first_result(self) -> None:
        """Move the focus to the first result row, when there is one."""
        if self._model.rowCount() == 0:
            return
        self._view.setFocus()
        self._view.setCurrentIndex(self._model.index(0, 0))

    # --- the list --------------------------------------------------------------------------
    def _list_key(self, key: int, modifiers: Qt.KeyboardModifier) -> bool:
        if key == _ESCAPE or (key == _UP and self._current_row() == 0):
            self._edit.setFocus()
            return True
        if key in _ENTER_KEYS:
            if modifiers & Qt.KeyboardModifier.ShiftModifier:
                return True  # Shift+Enter: the previous match in the preview; nothing here
            return self._open_current()
        return False

    def _current_row(self) -> int:
        return self._view.currentIndex().row()

    def _open_current(self) -> bool:
        """Open the hit under the cursor; False leaves Enter to the list (expand or collapse)."""
        entry = self._model.entry_at(self._current_row())
        hit = _hit_to_open(entry)
        if hit is None:
            return False
        self._open_hit(hit)
        return True


def _hit_to_open(entry: RowEntry | None) -> SearchHit | None:
    """The hit Enter opens: the row's own hit, or the first hit of an expanded file row."""
    if entry is None:
        return None
    if entry.kind is RowKind.FILE:
        if not entry.expanded:
            return None
        if entry.group is not None and entry.group.hits:
            return entry.group.hits[0]
    return entry.hit
