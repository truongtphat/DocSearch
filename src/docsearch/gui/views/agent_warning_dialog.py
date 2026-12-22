"""The warning dialogs of the AI agents section (M12-T06, D-094).

Two warnings exist: the cloud warning (before the switch goes on, and before any approval) and
the text warning (before an app may read document text). Each is one dialog with its text, an
"I understand" tick and OK / Cancel. OK stays disabled until the tick is set. The texts come from
the UI catalog; the English texts are the domain constants (``CLOUD_WARNING``, ``TEXT_WARNING``).
"""

from __future__ import annotations

from typing import Final

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.agents_vm import AgentWarning

WARNING_TEXT_KEYS: Final[dict[AgentWarning, str]] = {
    AgentWarning.CLOUD: "agents.warning_cloud",
    AgentWarning.TEXT: "agents.warning_text",
}
WARNING_TITLE_KEYS: Final[dict[AgentWarning, str]] = {
    AgentWarning.CLOUD: "agents.warning_title",
    AgentWarning.TEXT: "agents.text_warning_title",
}


class AgentWarningDialog(QDialog):
    """One warning with the "I understand" tick; OK is enabled only while the tick is set."""

    def __init__(
        self, warning: AgentWarning, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._warning = warning
        self._catalog = catalog
        self.setMinimumWidth(TOKENS.dialog_min_width)
        self._text = QLabel(self)
        self._text.setWordWrap(True)
        self.understand_box = QCheckBox(self)
        self._buttons = QDialogButtonBox(self)
        self.ok_button = self._buttons.addButton(QDialogButtonBox.StandardButton.Ok)
        self._buttons.addButton(QDialogButtonBox.StandardButton.Cancel)
        self.ok_button.setEnabled(False)
        self.understand_box.toggled.connect(self.ok_button.setEnabled)
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        layout = QVBoxLayout(self)
        layout.addWidget(self._text)
        layout.addWidget(self.understand_box)
        layout.addWidget(self._buttons)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()

    @property
    def warning(self) -> AgentWarning:
        """The warning this dialog shows."""
        return self._warning

    def text(self) -> str:
        """The warning text as shown."""
        return self._text.text()

    def done(self, result: int) -> None:
        """Close the dialog: stop listening to the catalog, then let Qt finish closing."""
        self._unsubscribe()
        super().done(result)

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t(WARNING_TITLE_KEYS[self._warning]))
        self._text.setText(self._catalog.t(WARNING_TEXT_KEYS[self._warning]))
        self.understand_box.setText(self._catalog.t("agents.understand"))
        cancel = self._buttons.button(QDialogButtonBox.StandardButton.Cancel)
        if cancel is not None:
            cancel.setText(self._catalog.t("agents.cancel"))


def ask_agent_warning(parent: QWidget | None, catalog: Catalog, warning: AgentWarning) -> bool:
    """Show the warning as a modal dialog; True only when it was accepted with the tick set."""
    dialog = AgentWarningDialog(warning, catalog, parent)
    accepted = dialog.exec() == int(QDialog.DialogCode.Accepted)
    return accepted and dialog.understand_box.isChecked()
