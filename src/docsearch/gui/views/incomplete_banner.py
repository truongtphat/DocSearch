"""The "index incomplete" line of the search page, with a Dismiss button (M14-T06).

The page shows or hides the whole line; the view model keeps the dismissal. The text stays in
the label, so :meth:`text` reads what the banner says.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import QHBoxLayout, QLabel, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import BANNER_DISMISS, INCOMPLETE_BANNER, named
from docsearch.gui.widgets.buttons import ActionButton, Variant


class IncompleteBanner(QWidget):
    """The banner text, and a Dismiss button that calls ``on_dismiss``."""

    def __init__(
        self, catalog: Catalog, on_dismiss: Callable[[], None], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setObjectName(INCOMPLETE_BANNER)
        self._catalog = catalog
        self._label = QLabel(self)
        self._label.setWordWrap(True)
        self._label.setProperty("role", "muted")
        self._dismiss = named(
            ActionButton(catalog.t("banner.dismiss"), Variant.GHOST, parent=self), BANNER_DISMISS
        )
        self._dismiss.clicked.connect(lambda _checked=False: on_dismiss())
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._label, 1)
        layout.addWidget(self._dismiss)
        catalog.subscribe(self._apply_texts)

    def text(self) -> str:
        """The sentence the banner shows."""
        return self._label.text()

    def set_text(self, text: str) -> None:
        """Replace the sentence; an empty text leaves the line empty."""
        self._label.setText(text)

    def dismiss_button(self) -> ActionButton:
        """The Dismiss button (tests and the page's tooltip checks)."""
        return self._dismiss

    def _apply_texts(self) -> None:
        self._dismiss.setText(self._catalog.t("banner.dismiss"))
