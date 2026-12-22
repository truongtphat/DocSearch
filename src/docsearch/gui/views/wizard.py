"""First-run wizard of the desktop app (M5-T08, M14-T18): three pages, one card each.

Page 1 chooses the language (two cards), page 2 the folders to read, page 3 says what happens next.
Finish saves the folders and the language in one save and starts the indexer through the view
model. Cancel or close saves nothing and puts the language of the settings back. Every visible text
comes from the UI text catalog, the buttons included.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QWidget, QWizard

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    FIRST_RUN_WIZARD,
    WIZARD_STEP_FOLDERS,
    WIZARD_STEP_LANGUAGE,
    WIZARD_STEP_START,
)
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.views.wizard_folders_page import NO_FOLDERS_KEY, FoldersPage
from docsearch.gui.views.wizard_language_page import LanguagePage
from docsearch.gui.views.wizard_start_page import StartPage
from docsearch.gui.widgets.polish import set_properties

__all__ = ["NO_FOLDERS_KEY", "FirstRunWizard"]

_BUTTONS: tuple[tuple[QWizard.WizardButton, str], ...] = (
    (QWizard.WizardButton.BackButton, "wizard.back"),
    (QWizard.WizardButton.NextButton, "wizard.next"),
    (QWizard.WizardButton.FinishButton, "wizard.start"),
    (QWizard.WizardButton.CancelButton, "wizard.cancel"),
)
_PRIMARY_BUTTONS = (QWizard.WizardButton.NextButton, QWizard.WizardButton.FinishButton)


class FirstRunWizard(QWizard):
    """The wizard window. ``exec()`` returns once the user finished or cancelled."""

    def __init__(
        self, vm: WizardViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self.setMinimumSize(TOKENS.wizard_min_width, TOKENS.wizard_min_height)
        self._language_page = LanguagePage(vm, catalog, self)
        self._folders_page = FoldersPage(vm, catalog, self)
        self._start_page = StartPage(vm, catalog, self)
        self.setObjectName(FIRST_RUN_WIZARD)
        self._language_page.setObjectName(WIZARD_STEP_LANGUAGE)
        self._folders_page.setObjectName(WIZARD_STEP_FOLDERS)
        self._start_page.setObjectName(WIZARD_STEP_START)
        for page in (self._language_page, self._folders_page, self._start_page):
            self.addPage(page)
        for which in _PRIMARY_BUTTONS:
            button = self.button(which)
            if button is not None:
                button.setProperty("primary", True)
                set_properties(button, {})  # Qt styled the button before: style it again
        back = self.button(QWizard.WizardButton.BackButton)
        if back is not None:
            # Qt's Aero style gives Back no focus policy, so the keyboard could not reach it.
            back.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.currentIdChanged.connect(lambda _page_id: self._apply_button_texts())
        self._apply_texts()
        self._unsubscribe = catalog.subscribe(self._apply_texts)

    def _apply_texts(self) -> None:
        self.setWindowTitle(self._catalog.t("wizard.title"))
        self._apply_button_texts()

    def _apply_button_texts(self) -> None:
        """The four buttons in the current language, again after every page change."""
        for which, key in _BUTTONS:
            text = self._catalog.t(key)
            self.setButtonText(which, text)
            # Qt's Aero style clears the text of the Back button, so the button gets it too.
            button = self.button(which)
            if button is not None:
                button.setText(text)

    def done(self, result: int) -> None:
        """Close the wizard. Anything but Finish saves nothing and puts the language back."""
        if result != QDialog.DialogCode.Accepted:
            self._vm.cancel()
        self._unsubscribe()
        self._folders_page.dispose()
        self._start_page.dispose()
        super().done(result)

    def accept(self) -> None:
        """Finish: the view model saves and starts the indexer; a failure stays on this page."""
        if self._vm.finish():
            super().accept()
            return
        self._start_page.show_error(self._vm.error or NO_FOLDERS_KEY)
