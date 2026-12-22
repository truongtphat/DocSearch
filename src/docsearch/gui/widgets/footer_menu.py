"""The ``⋯`` menu of the status footer (M14-T06): Update now, the only entry since M14-T25.

The entry calls the same view-model method as the old footer button did. Start is the footer's
one button (Resume starts a stopped indexer) and Details is gone with the Overview's problem cards.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import FOOTER_UPDATE_NOW
from docsearch.gui.widgets.own_mark import mark_own_glyph


class FooterMenu(QToolButton):
    """A flat ``⋯`` button that opens the menu with the footer's secondary actions."""

    def __init__(
        self,
        catalog: Catalog,
        *,
        update: Callable[[], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._menu = QMenu(self)
        self.update_action = _action(self._menu, update)
        self.update_action.setObjectName(FOOTER_UPDATE_NOW)
        self.setMenu(self._menu)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        mark_own_glyph(self)
        self.setAutoRaise(True)
        self.retranslate()

    def retranslate(self) -> None:
        """Take every visible text from the catalog again (language change)."""
        self.setText(self._catalog.t("footer.more_mark"))
        self.setToolTip(self._catalog.t("footer.more"))
        self.setAccessibleName(self._catalog.t("footer.more"))
        self.update_action.setText(self._catalog.t("control.update_now"))


def _action(menu: QMenu, handler: Callable[[], None]) -> QAction:
    """An action of ``menu`` that calls ``handler`` (the signal's checked flag is ignored)."""
    action = QAction(menu)
    action.triggered.connect(lambda _checked=False: handler())
    menu.addAction(action)
    return action
