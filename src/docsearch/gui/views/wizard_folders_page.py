"""Page 2 of the first-run wizard: the folders to read (M5-T08, M14-T18).

Two check boxes, Documents and Desktop, show the real path under them in muted text; a box for a
folder that does not exist is left out. Ticking a box adds the folder, unticking removes it, and a
refusal (an overlap with a chosen folder) puts the box back. Other folders are chosen with the
"choose another" button and listed with a Remove button each. Nothing is chosen for the user.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
    QWizardPage,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import WIZARD_FOLDER_ADD, named
from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder, WizardViewModel
from docsearch.gui.views.settings_sections import button_row
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.layouts import clear_layout
from docsearch.gui.widgets.path_label import ElidedPathLabel

NO_FOLDERS_KEY = "wizard.no_folders"


def _keep_focus(widget: QWidget | None) -> None:
    """Give the focus back to ``widget`` when the wizard moved it (Qt does so when Next changes).

    A keyboard user who ticks a box stays on that box, so the next Tab goes on from there.
    """
    if widget is not None and widget.isVisible() and QApplication.focusWidget() is not widget:
        widget.setFocus(Qt.FocusReason.OtherFocusReason)


class FoldersPage(QWizardPage):
    """Page 2: the suggested check boxes, the other chosen folders, and the add button."""

    def __init__(self, vm: WizardViewModel, catalog: Catalog, parent: QWidget) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._problem: str | None = None
        self._suggested: tuple[SuggestedFolder, ...] = vm.suggested
        self._boxes: list[tuple[SuggestedFolder, QCheckBox]] = []
        self._welcome = QLabel(self)
        self._welcome.setWordWrap(True)
        self._other_title = QLabel(self)
        self._other_title.setWordWrap(True)
        self._other_rows = QVBoxLayout()
        self._add = named(QPushButton(self), WIZARD_FOLDER_ADD)
        self._message = QLabel(self)
        self._message.setWordWrap(True)
        self._add.clicked.connect(self._on_add)
        card = Card("", self)
        card.body().addWidget(self._welcome)
        for item in self._suggested:
            card.body().addWidget(self._suggested_box(item))
            card.body().addWidget(ElidedPathLabel(item.path, self))
        card.body().addWidget(self._other_title)
        card.body().addLayout(self._other_rows)
        card.body().addLayout(button_row(self._add))
        card.body().addWidget(self._message)
        layout = QVBoxLayout(self)
        layout.addWidget(card)
        self._unsubscribe = catalog.subscribe(self._apply_texts)
        self._apply_texts()

    def dispose(self) -> None:
        """Stop listening to the catalog (the wizard has finished)."""
        self._unsubscribe()

    def isComplete(self) -> bool:  # noqa: N802 - Qt virtual method name, must match QWizardPage
        """The Next and Finish buttons need at least one folder."""
        return self._vm.can_finish

    def _suggested_box(self, item: SuggestedFolder) -> QCheckBox:
        box = QCheckBox(self)
        box.clicked.connect(lambda checked=False, item=item: self._on_ticked(item, checked))
        self._boxes.append((item, box))
        return box

    def _apply_texts(self) -> None:
        self.setTitle(self._catalog.t("wizard.page_folders"))
        self._welcome.setText(self._catalog.t("wizard.welcome"))
        for item, box in self._boxes:
            box.setText(self._catalog.t(item.name_key))
        self._other_title.setText(self._catalog.t("wizard.other_folders"))
        self._add.setText(self._catalog.t("wizard.add"))
        self._sync()

    def _sync(self) -> None:
        """Show the view model's folders: boxes, other rows, message, and the Next state."""
        for item, box in self._boxes:
            box.setChecked(self._vm.is_chosen(item.path))
        self._rebuild_other_rows()
        key = self._problem or (None if self._vm.can_finish else NO_FOLDERS_KEY)
        self._message.setText("" if key is None else self._catalog.t(key))
        self.completeChanged.emit()

    def _rebuild_other_rows(self) -> None:
        clear_layout(self._other_rows)
        shown = {item.path for item in self._suggested}
        for path in self._vm.roots:
            if path not in shown:
                self._other_rows.addWidget(self._other_row(path))
        self._other_title.setVisible(self._other_rows.count() > 0)

    def _other_row(self, path: Path) -> QWidget:
        """One chosen folder: its path, elided, and a Remove button."""
        row = QWidget(self)
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(ElidedPathLabel(path, row), 1)
        remove = QPushButton(self._catalog.t("wizard.remove"), row)
        remove.clicked.connect(lambda _checked=False, path=path: self._on_remove(path))
        layout.addWidget(remove)
        return row

    def _on_ticked(self, item: SuggestedFolder, checked: bool) -> None:
        focus = QApplication.focusWidget()
        if checked:
            self._problem = self._vm.add(item.path)
        else:
            self._vm.remove(item.path)
            self._problem = None
        self._sync()
        _keep_focus(focus)

    def _on_add(self) -> None:
        chosen = QFileDialog.getExistingDirectory(self, self._catalog.t("wizard.choose_title"))
        if not chosen:
            return
        self._problem = self._vm.add(Path(chosen))
        self._sync()

    def _on_remove(self, path: Path) -> None:
        self._vm.remove(path)
        self._problem = None
        self._sync()
