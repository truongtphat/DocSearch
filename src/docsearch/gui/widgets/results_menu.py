"""The results header's ``⋯`` menu (M14-T08): Save search and Export to Excel, moved out of the
filter row. The menu holds the views' own ``QAction`` objects, so their texts and enabled states
are the same as before. The texts come from the catalog.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import RESULTS_MENU
from docsearch.gui.widgets.own_mark import mark_own_glyph


class ResultsMenuButton(QToolButton):
    """A ``⋯`` button that pops up a menu of the given actions (the same objects)."""

    def __init__(
        self, actions: Sequence[QAction], catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName(RESULTS_MENU)
        self._catalog = catalog
        self._menu = QMenu(self)
        for action in actions:
            self._menu.addAction(action)
        self.setMenu(self._menu)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        mark_own_glyph(self)
        catalog.subscribe(self._apply_texts)
        self._apply_texts()

    @property
    def menu_actions(self) -> tuple[QAction, ...]:
        """The actions in the menu, in order."""
        return tuple(self._menu.actions())

    def _apply_texts(self) -> None:
        self.setText(self._catalog.t("results.more_mark"))
        self.setToolTip(self._catalog.t("results.more"))
