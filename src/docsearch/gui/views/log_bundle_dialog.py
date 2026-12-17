"""The "Save logs for support" dialog (M13-T23), drawn from :class:`LogBundleViewModel`.

Top to bottom: the warning (the logs hold names of files and folders), the day choices (1, 7 or
30 days, default 7), the Save button with the result line, and Close. Save opens the chooser
(``*.zip``, proposed name ``docsearch-logs-YYYY-MM-DD.zip``) and then saves through the view
model; the dialog offers nothing that sends a file anywhere. Esc closes the dialog. Every text
comes from the catalog and is set again on a language change.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QRadioButton,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.log_bundle_vm import DAY_CHOICES, LogBundleViewModel
from docsearch.gui.widgets.card import Card


def ask_bundle_target(parent: QWidget, vm: LogBundleViewModel) -> Path | None:
    """The save dialog for the zip; None when the user cancels. Qt asks before a replace."""
    name, _selected_filter = QFileDialog.getSaveFileName(
        parent, vm.title(), vm.proposed_name(), vm.file_filter()
    )
    return Path(name) if name else None


class LogBundleDialog(QDialog):
    """Choose the days, see the warning, save the zip, read the result."""

    def __init__(
        self, vm: LogBundleViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self.setMinimumSize(TOKENS.dialog_min_width, TOKENS.dialog_min_height)
        self._warning = QLabel(self)
        self._warning.setWordWrap(True)
        self._days_title = QLabel(self)
        self._group = QButtonGroup(self)
        self._radios: dict[int, QRadioButton] = {}
        self._build_choices()
        self._save = QPushButton(self)
        self._save.setProperty("primary", True)
        self._save.clicked.connect(lambda _checked=False: self._on_save())
        self._close = QPushButton(self)
        self._close.clicked.connect(lambda _checked=False: self.reject())
        self._result = QLabel(self)
        self._result.setWordWrap(True)
        self._build_layout()
        self._unsubscribers = [vm.subscribe(self._render), catalog.subscribe(self._render)]
        self._render()

    def _build_choices(self) -> None:
        self._group.setExclusive(True)
        for days in DAY_CHOICES:
            radio = QRadioButton(self)
            radio.toggled.connect(lambda checked, value=days: self._on_toggled(value, checked))
            self._group.addButton(radio)
            self._radios[days] = radio

    def _build_layout(self) -> None:
        card = Card(parent=self)
        card.body().addWidget(self._warning)
        card.body().addWidget(self._days_title)
        for days in DAY_CHOICES:
            card.body().addWidget(self._radios[days])
        card.body().addWidget(self._result)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self._save)
        row.addWidget(self._close)
        card.body().addLayout(row)
        layout = QVBoxLayout(self)
        layout.addWidget(card)

    # --- events ----------------------------------------------------------------------------
    def done(self, result: int) -> None:
        """Close the dialog: stop listening to the view model and the catalog."""
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        super().done(result)

    def _on_toggled(self, days: int, checked: bool) -> None:
        if checked:
            self._vm.set_days(days)

    def _on_save(self) -> None:
        if self._vm.busy:
            return
        target = ask_bundle_target(self, self._vm)
        if target is not None:
            self._vm.save(target)

    # --- drawing ---------------------------------------------------------------------------
    def _render(self) -> None:
        t = self._catalog.t
        self.setWindowTitle(self._vm.title())
        self._warning.setText(self._vm.warning())
        self._days_title.setText(t("log.save_days_label"))
        for days, label in self._vm.day_options():
            radio = self._radios[days]
            radio.setText(label)
            radio.setAccessibleName(label)
            radio.setChecked(days == self._vm.days)
        self._save.setText(t("log.save_button"))
        self._save.setAccessibleName(t("log.save_button"))
        self._save.setEnabled(not self._vm.busy)
        self._close.setText(t("log.save_close"))
        self._result.setText(self._vm.message() or "")
        self._result.setAccessibleName(self._vm.message() or "")
