"""Page 3 of the first-run wizard: what happens when reading starts (M5-T08, M14-T18).

The text says what happens next in plain words; below it, the chosen folders, each with its full
path in a tooltip when it is elided. A failed save shows its message here.
"""

from __future__ import annotations

from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget, QWizardPage

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.layouts import clear_layout
from docsearch.gui.widgets.path_label import ElidedPathLabel


class StartPage(QWizardPage):
    """Page 3: the start text, the folders that will be read, and the last error."""

    def __init__(self, vm: WizardViewModel, catalog: Catalog, parent: QWidget) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._text = QLabel(self)
        self._text.setWordWrap(True)
        self._chosen_title = QLabel(self)
        self._chosen_title.setWordWrap(True)
        self._folders = QVBoxLayout()
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        card = Card("", self)
        card.body().addWidget(self._text)
        card.body().addWidget(self._chosen_title)
        card.body().addLayout(self._folders)
        card.body().addWidget(self._message)
        layout = QVBoxLayout(self)
        layout.addWidget(card)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()

    def dispose(self) -> None:
        """Stop listening to the catalog (the wizard has finished)."""
        self._unsubscribe()

    def initializePage(self) -> None:  # noqa: N802 - Qt name
        """List the folders as they are each time the page is entered."""
        self._show_folders()
        self._message.setText("")

    def show_error(self, key: str) -> None:
        """Show the catalog text of a problem that stopped the finish."""
        self._message.setText(self._catalog.t(key))

    def _apply_texts(self) -> None:
        self.setTitle(self._catalog.t("wizard.page_start"))
        self._text.setText(self._catalog.t("wizard.start_text"))
        self._chosen_title.setText(self._catalog.t("wizard.chosen_folders"))
        self._show_folders()

    def _show_folders(self) -> None:
        clear_layout(self._folders)
        for path in self._vm.roots:
            self._folders.addWidget(ElidedPathLabel(path, self))
