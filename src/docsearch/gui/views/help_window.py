"""The Help window: the user guide shown inside the app (M8-T15, D-070).

A non-modal dialog with a read-only text browser. The guide is Markdown; the browser renders it
and finds its pictures in the guide's folder (``setSearchPaths``). Links do not open anything
outside the app. The window draws the text it is given; it reads no file and knows no language.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout, QWidget

from docsearch.gui.theme import TOKENS


class HelpWindow(QDialog):
    """A window that shows one Markdown guide, read-only, with its pictures."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._browser = QTextBrowser(self)
        self._browser.setReadOnly(True)
        self._browser.setOpenExternalLinks(False)
        layout = QVBoxLayout(self)
        layout.addWidget(self._browser)
        self.resize(TOKENS.help_width, TOKENS.help_height)
        self.setMinimumSize(TOKENS.dialog_min_width, TOKENS.dialog_min_height)

    def browser(self) -> QTextBrowser:
        """The text browser (tests read its document)."""
        return self._browser

    def show_guide(self, title: str, markdown: str, folder: Path) -> None:
        """Show ``markdown`` under ``title``; pictures are looked up in ``folder``.

        The window is shown again (or raised) when it is already open.
        """
        self.setWindowTitle(title)
        self._browser.setSearchPaths([str(folder)])
        self._browser.setMarkdown(markdown)
        self.show()
        self.raise_()
        self.activateWindow()
