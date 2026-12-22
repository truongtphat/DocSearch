"""Footer label of the main window: "DocSearch <version> · by <author> · GitHub" (M12-T13, D-092).

The GitHub part is a link. ``setOpenExternalLinks`` hands the user's click to Qt, which asks the
operating system to open the default browser. Nothing here opens a URL or a connection. The
label follows the catalog: it is drawn again after every language change.
"""

from __future__ import annotations

import html
from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from docsearch.common.about import AUTHOR, REPO_URL, app_version
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import ABOUT_LINK
from docsearch.gui.theme.tokens import TOKENS

_INTERACTION: Final = (
    Qt.TextInteractionFlag.LinksAccessibleByMouse | Qt.TextInteractionFlag.LinksAccessibleByKeyboard
)


class AboutLabel(QLabel):
    """Version, author and the link to the source code, in the muted colour of the footer."""

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName(ABOUT_LINK)
        self._catalog = catalog
        self.setTextFormat(Qt.TextFormat.RichText)
        self.setOpenExternalLinks(True)
        self.setTextInteractionFlags(_INTERACTION)
        # Always shown whole: the status line next to it gives way instead.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)
        self._unsubscribe = catalog.subscribe(self._render)
        self.destroyed.connect(lambda *_args: self._unsubscribe())
        self._render()

    def link_url(self) -> str:
        """The address the GitHub link points to."""
        return REPO_URL

    def plain_text(self) -> str:
        """The label as a reader sees it: the HTML rendered, without tags."""
        document = QTextDocument()
        document.setHtml(self.text())
        return document.toPlainText().strip()

    def _render(self) -> None:
        self.setText(self._document_html())
        self.setToolTip(self._catalog.t("about.github_tip"))
        self.setMinimumWidth(self.sizeHint().width())  # never cut off; see the size policy

    def _document_html(self) -> str:
        line = html.escape(self._catalog.t("about.line", version=app_version(), author=AUTHOR))
        github = html.escape(self._catalog.t("about.github"))
        href = html.escape(REPO_URL, quote=True)
        return (
            f'<span style="color: {TOKENS.muted};">{line}</span> '
            f'<a href="{href}" style="color: {TOKENS.primary}; text-decoration: none;">'
            f"{github}</a>"
        )
