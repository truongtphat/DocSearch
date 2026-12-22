"""The Qt side of the result actions (M5-T05, M14-T19): the system clipboard and the ``QAction``
objects of a result.

``ResultActions`` is the thin Qt part: one ``QAction`` per result action, labelled from the
catalog. It remembers the hit chosen by the context menu and calls the view model with it.
``QtClipboard`` is the clipboard the view model copies to. Both are re-exported by
``docsearch.gui.actions``, so the old import path keeps working.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction, QGuiApplication

from docsearch.domain.models import SearchHit
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    RESULT_COPY_PATH,
    RESULT_COPY_TEXT,
    RESULT_MAKE_COPY,
    RESULT_OPEN_AT_PAGE,
    RESULT_PRINT,
    RESULT_SHOW_IN_FOLDER,
)

if TYPE_CHECKING:
    from docsearch.gui.actions import ActionsViewModel


class QtClipboard:
    """The system clipboard, through ``QGuiApplication``."""

    def set_text(self, text: str) -> None:
        """Replace the clipboard text with ``text``."""
        QGuiApplication.clipboard().setText(text)


class ResultActions(QObject):
    """The result actions as ``QAction`` objects, labelled from the catalog (M5-T05).

    The context menu calls :meth:`choose` with the hit under the mouse before it shows the
    actions; each action then runs on that hit.
    """

    def __init__(
        self,
        actions: ActionsViewModel,
        catalog: Catalog,
        parent: QObject | None = None,
        *,
        named: bool = False,
    ) -> None:
        super().__init__(parent)
        self._actions = actions
        self._catalog = catalog
        self._named = named
        self._hit: SearchHit | None = None
        self._entries: list[tuple[QAction, str]] = []
        self.open_page = self._entry("action.open_page", actions.open_at_page, RESULT_OPEN_AT_PAGE)
        self.show_folder = self._entry(
            "action.show_folder", actions.show_in_folder, RESULT_SHOW_IN_FOLDER
        )
        self.copy_path = self._entry("action.copy_path", actions.copy_path, RESULT_COPY_PATH)
        self.copy_text = self._entry("action.copy_text", actions.copy_text, RESULT_COPY_TEXT)
        self.print_file = self._entry("action.print", actions.print_file, RESULT_PRINT)
        self.searchable_copy = self._entry(
            "action.searchable_copy", actions.make_searchable_copy, RESULT_MAKE_COPY
        )
        catalog.subscribe(self.retext)
        self.retext()

    def choose(self, hit: SearchHit | None) -> None:
        """The hit the next action runs on; ``None`` makes the actions do nothing."""
        self._hit = hit

    def entries(self) -> tuple[QAction, ...]:
        """Every action, in menu order."""
        return tuple(action for action, _key in self._entries)

    def retext(self) -> None:
        """Set every label again (after a language change)."""
        for action, key in self._entries:
            action.setText(self._catalog.t(key))

    def _entry(self, key: str, handler: Callable[[SearchHit], None], name: str) -> QAction:
        action = QAction(self._catalog.t(key), self)
        if self._named:
            action.setObjectName(name)
        action.triggered.connect(lambda _checked=False: self._run(handler))
        self._entries.append((action, key))
        return action

    def _run(self, handler: Callable[[SearchHit], None]) -> None:
        hit = self._hit
        if hit is not None:
            handler(hit)
