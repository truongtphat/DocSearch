"""The "How to connect" dialog of the AI agents section (M12-T06).

Three read-only snippets, one per kind of agent app, each with a Copy button. The snippets come
from ``ConnectSnippets`` (the service builds them); the dialog only shows and copies them.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.agents_vm import ConnectSnippets

SNIPPET_BOX_HEIGHT_PX: Final = 110
SNIPPET_KEYS: Final[tuple[str, ...]] = (
    "agents.connect_desktop",
    "agents.connect_code",
    "agents.connect_other",
)


class AgentConnectDialog(QDialog):
    """The three setup snippets, each with a Copy button, and a Close button."""

    def __init__(
        self, snippets: ConnectSnippets, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self.setMinimumWidth(TOKENS.dialog_min_width)
        self._labels: list[QLabel] = []
        self._copies: list[QPushButton] = []
        self._boxes: list[QPlainTextEdit] = []
        texts = (snippets.desktop, snippets.code, snippets.generic)
        layout = QVBoxLayout(self)
        self._title = QLabel(self)
        self._title.setProperty("role", "title")
        layout.addWidget(self._title)
        for text in texts:
            layout.addLayout(self._snippet_block(text))
        close_row = QHBoxLayout()
        close_row.addStretch(1)
        self._close = QPushButton(self)
        self._close.setProperty("primary", True)
        self._close.clicked.connect(self.accept)
        close_row.addWidget(self._close)
        layout.addLayout(close_row)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()

    def snippet_texts(self) -> tuple[str, ...]:
        """The three snippets as shown, in the order desktop, code, other."""
        return tuple(box.toPlainText() for box in self._boxes)

    def copy_snippet(self, index: int) -> None:
        """Put the snippet at ``index`` on the clipboard (the Copy button does this)."""
        QGuiApplication.clipboard().setText(self._boxes[index].toPlainText())

    def done(self, result: int) -> None:
        """Close the dialog: stop listening to the catalog, then let Qt finish closing."""
        self._unsubscribe()
        super().done(result)

    def _snippet_block(self, text: str) -> QVBoxLayout:
        block = QVBoxLayout()
        label = QLabel(self)
        label.setWordWrap(True)
        box = QPlainTextEdit(self)
        box.setProperty("role", "code")
        box.setReadOnly(True)
        box.setPlainText(text)
        box.setFixedHeight(SNIPPET_BOX_HEIGHT_PX)
        copy = QPushButton(self)
        index = len(self._boxes)
        copy.clicked.connect(lambda _checked=False, i=index: self.copy_snippet(i))
        row = QHBoxLayout()
        row.addWidget(label, 1)
        row.addWidget(copy)
        block.addLayout(row)
        block.addWidget(box)
        self._labels.append(label)
        self._copies.append(copy)
        self._boxes.append(box)
        return block

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t("agents.connect_title"))
        self._title.setText(self._catalog.t("agents.connect_title"))
        for key, label, copy in zip(SNIPPET_KEYS, self._labels, self._copies, strict=True):
            label.setText(self._catalog.t(key))
            copy.setText(self._catalog.t("agents.copy"))
        self._close.setText(self._catalog.t("agents.close"))
