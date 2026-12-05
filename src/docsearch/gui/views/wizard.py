"""First-run wizard of the desktop app (M5-T08): two pages, source folders only.

Page 1 lists the folders to search (Add, Remove). Page 2 says what happens next; its Finish
button reads "Start reading". Finishing saves the folders and starts the indexer through the
view model. Every visible text comes from the UI text catalog.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QLabel,
    QListWidget,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWizard,
    QWizardPage,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.widgets.card import Card

NO_FOLDERS_KEY = "wizard.no_folders"


class _FoldersPage(QWizardPage):
    """Page 1: the folders to search."""

    def __init__(self, vm: WizardViewModel, catalog: Catalog, parent: QWidget) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._welcome = QLabel(self)
        self._welcome.setWordWrap(True)
        self._list = QListWidget(self)
        self._add = QPushButton(self)
        self._remove = QPushButton(self)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._add.clicked.connect(self._on_add)
        self._remove.clicked.connect(self._on_remove)
        card = Card("", self)
        for widget in (self._welcome, self._list, self._add, self._remove, self._message):
            card.body().addWidget(widget)
        layout = QVBoxLayout(self)
        layout.addWidget(card)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()
        self._refresh()

    def dispose(self) -> None:
        """Stop listening to the catalog (the wizard has finished)."""
        self._unsubscribe()

    def isComplete(self) -> bool:  # noqa: N802 - Qt virtual method name, must match QWizardPage
        """The Next and Finish buttons need at least one folder."""
        return self._vm.can_finish

    def _apply_texts(self) -> None:
        self.setTitle(self._catalog.t("wizard.page_folders"))
        self._welcome.setText(self._catalog.t("wizard.welcome"))
        self._add.setText(self._catalog.t("wizard.add"))
        self._remove.setText(self._catalog.t("wizard.remove"))
        self._refresh()

    def _refresh(self) -> None:
        self._list.clear()
        for path in self._vm.roots:
            self._list.addItem(str(path))
        self._message.setText("" if self._vm.can_finish else self._catalog.t(NO_FOLDERS_KEY))
        self.completeChanged.emit()

    def _on_add(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._catalog.t("wizard.choose_title"))
        if not chosen:
            return
        problem = self._vm.add(Path(chosen))
        self._refresh()
        if problem is not None:
            self._message.setText(self._catalog.t(problem))

    def _on_remove(self) -> None:
        row = self._list.currentRow()
        if 0 <= row < len(self._vm.roots):
            self._vm.remove(self._vm.roots[row])
            self._refresh()


class _StartPage(QWizardPage):
    """Page 2: what happens when reading starts."""

    def __init__(self, catalog: Catalog, parent: QWidget) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._text = QLabel(self)
        self._text.setWordWrap(True)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        card = Card("", self)
        card.body().addWidget(self._text)
        card.body().addWidget(self._message)
        layout = QVBoxLayout(self)
        layout.addWidget(card)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()

    def dispose(self) -> None:
        """Stop listening to the catalog (the wizard has finished)."""
        self._unsubscribe()

    def _apply_texts(self) -> None:
        self.setTitle(self._catalog.t("wizard.page_start"))
        self._text.setText(self._catalog.t("wizard.start_text"))

    def show_error(self, key: str) -> None:
        """Show the catalog text of a problem that stopped the finish."""
        self._message.setText(self._catalog.t(key))


class FirstRunWizard(QWizard):
    """The wizard window. ``exec()`` returns once the user finished or cancelled."""

    def __init__(
        self, vm: WizardViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self.setMinimumSize(TOKENS.wizard_min_width, TOKENS.wizard_min_height)
        self._folders_page = _FoldersPage(vm, catalog, self)
        self.addPage(self._folders_page)
        self._start_page = _StartPage(catalog, self)
        self.addPage(self._start_page)
        self.setButtonText(QWizard.WizardButton.FinishButton, catalog.t("wizard.start"))
        self.setWindowTitle(catalog.t("wizard.title"))
        for which in (QWizard.WizardButton.NextButton, QWizard.WizardButton.FinishButton):
            button = self.button(which)
            if button is not None:
                button.setProperty("primary", True)
        self._unsubscribe = catalog.subscribe(self._apply_texts)

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t("wizard.title"))
        self.setButtonText(QWizard.WizardButton.FinishButton, self._catalog.t("wizard.start"))

    def done(self, result: int) -> None:
        """Close the wizard: stop listening to the catalog, then let Qt finish closing."""
        self._unsubscribe()
        self._folders_page.dispose()
        self._start_page.dispose()
        super().done(result)

    def accept(self) -> None:
        """Finish: the view model saves the folders and starts the indexer; a failure stays here."""
        if self._vm.finish():
            super().accept()
            return
        self._start_page.show_error(self._vm.error or NO_FOLDERS_KEY)
