"""The ``⋯`` menu of the status footer (M14-T06): Start, Update now and Details, not dropped.

The three actions call the same view-model methods (or the Details callback) as the buttons did
before the footer was slimmed. Details is only in the menu when a callback is given.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QToolButton, QWidget

from docsearch.gui.i18n import Catalog


class FooterMenu(QToolButton):
    """A flat ``⋯`` button that opens the menu with the footer's secondary actions."""

    def __init__(
        self,
        catalog: Catalog,
        *,
        start: Callable[[], None],
        update: Callable[[], None],
        details: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._menu = QMenu(self)
        self.start_action = _action(self._menu, start)
        self.update_action = _action(self._menu, update)
        self.details_action: QAction | None = None
        if details is not None:
            self.details_action = _action(self._menu, details)
        self.setMenu(self._menu)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setAutoRaise(True)
        self.retranslate()

    def set_start_enabled(self, enabled: bool) -> None:
        """Start is offered only while the indexer is stopped; the entry is greyed otherwise."""
        self.start_action.setEnabled(enabled)

    def retranslate(self) -> None:
        """Take every visible text from the catalog again (language change)."""
        self.setText(self._catalog.t("footer.more_mark"))
        self.setToolTip(self._catalog.t("footer.more"))
        self.setAccessibleName(self._catalog.t("footer.more"))
        self.start_action.setText(self._catalog.t("control.start"))
        self.update_action.setText(self._catalog.t("control.update_now"))
        if self.details_action is not None:
            self.details_action.setText(self._catalog.t("control.details"))


def _action(menu: QMenu, handler: Callable[[], None]) -> QAction:
    """An action of ``menu`` that calls ``handler`` (the signal's checked flag is ignored)."""
    action = QAction(menu)
    action.triggered.connect(lambda _checked=False: handler())
    menu.addAction(action)
    return action
