"""The Advanced section of the settings (M5-T08, moved out of the dialog in M14-T05).

Behind a warning: the scanned-page mode, the scan resolution, the files read at once, the folders
to skip, and Rebuild index / Delete index. Rebuild and Delete ask for confirmation first; the
rebuild question shows its time estimate.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtWidgets import (
    QComboBox,
    QInputDialog,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QWidget,
)

from docsearch.domain.enums import OcrMode
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.settings_vm import (
    WORKERS_MAX,
    WORKERS_MIN,
    SettingsViewModel,
    describe_estimate,
)
from docsearch.gui.views.settings_sections import SettingsSection, ShowMessage, select_data
from docsearch.services.maintenance import RebuildEstimate

OCR_LABEL_KEYS: dict[OcrMode, str] = {
    OcrMode.INDEX_ONLY: "settings.ocr_index_only",
    OcrMode.INDEX_AND_COPY: "settings.ocr_index_copy",
    OcrMode.ON_DEMAND: "settings.ocr_on_demand",
}
DPI_MIN = 150
DPI_MAX = 400


class AdvancedSection(SettingsSection):
    """Scanned files, skipped folders and the index maintenance buttons."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
        *,
        show: ShowMessage,
    ) -> None:
        super().__init__(catalog, parent)
        self._vm = vm
        self._show = show
        self._build_ocr_card()
        self._build_excluded_card()
        self.finish_groups()

    # --- building -----------------------------------------------------------------------
    def _build_ocr_card(self) -> None:
        self._warning = QLabel(self)
        self._warning.setWordWrap(True)
        self._ocr_title = QLabel(self)
        self._ocr_mode = QComboBox(self)
        for mode in OcrMode:
            self._ocr_mode.addItem("", mode)
        self._ocr_mode.currentIndexChanged.connect(self._on_ocr_changed)
        self._dpi_title = QLabel(self)
        self._dpi = QSpinBox(self)
        self._dpi.setRange(DPI_MIN, DPI_MAX)
        self._dpi.valueChanged.connect(self._vm.set_dpi)
        self._workers_title = QLabel(self)
        self._workers = QSpinBox(self)
        self._workers.setRange(WORKERS_MIN, WORKERS_MAX)
        self._workers.valueChanged.connect(self._vm.set_workers)
        self.add_group(
            "settings.group_ocr",
            (
                self._warning,
                self._ocr_title,
                self._ocr_mode,
                self._dpi_title,
                self._dpi,
                self._workers_title,
                self._workers,
            ),
        )

    def _build_excluded_card(self) -> None:
        self._excluded_title = QLabel(self)
        self._excluded = QListWidget(self)
        self._excluded_add = QPushButton(self)
        self._excluded_remove = QPushButton(self)
        self._excluded_add.clicked.connect(self._on_add_excluded)
        self._excluded_remove.clicked.connect(self._on_remove_excluded)
        self._rebuild = QPushButton(self)
        self._delete = QPushButton(self)
        self._rebuild.clicked.connect(self._on_rebuild)
        self._delete.clicked.connect(self._on_delete)
        self.add_group(
            "settings.group_other",
            (
                self._excluded_title,
                self._excluded,
                self._excluded_add,
                self._excluded_remove,
                self._rebuild,
                self._delete,
            ),
        )

    # --- texts and values ----------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set every text of the section from the catalog (values are not touched)."""
        self.apply_card_titles()
        self._warning.setText(self._catalog.t("settings.advanced_warning"))
        self._ocr_title.setText(self._catalog.t("settings.ocr_mode"))
        for index, mode in enumerate(OcrMode):
            self._ocr_mode.setItemText(index, self._catalog.t(OCR_LABEL_KEYS[mode]))
        self._dpi_title.setText(self._catalog.t("settings.dpi"))
        self._workers_title.setText(self._catalog.t("settings.workers"))
        self._excluded_title.setText(self._catalog.t("settings.excluded"))
        self._excluded_add.setText(self._catalog.t("settings.add"))
        self._excluded_remove.setText(self._catalog.t("settings.remove"))
        self._rebuild.setText(self._catalog.t("settings.rebuild"))
        self._delete.setText(self._catalog.t("settings.delete"))

    def reload_values(self) -> None:
        """Copy the view model's values into the widgets."""
        self._dpi.setValue(self._vm.dpi)
        self._workers.setValue(self._vm.workers)
        select_data(self._ocr_mode, self._vm.ocr_mode)

    def reload_excluded(self) -> None:
        """Fill the list of skipped folders from the view model."""
        self._excluded.clear()
        self._excluded.addItems(list(self._vm.excluded_folders))

    # --- handlers ------------------------------------------------------------------------
    def _on_ocr_changed(self, index: int) -> None:
        mode = self._ocr_mode.itemData(index)
        if isinstance(mode, OcrMode):
            self._vm.set_ocr_mode(mode)

    def _on_add_excluded(self) -> None:
        name, ok = QInputDialog.getText(
            self,
            self._catalog.t("settings.excluded_title"),
            self._catalog.t("settings.excluded_label"),
        )
        if ok and not self._vm.add_excluded(name):
            self._show(None)
        self.reload_excluded()

    def _on_remove_excluded(self) -> None:
        item = self._excluded.currentItem()
        if item is not None:
            self._vm.remove_excluded(item.text())
            self.reload_excluded()

    def _on_rebuild(self) -> None:
        self._vm.request_estimate(self._confirm_rebuild)

    def _confirm_rebuild(self, estimate: RebuildEstimate | None) -> None:
        text = self._catalog.t(
            "rebuild.confirm_text", estimate=describe_estimate(estimate, self._catalog)
        )
        answer = QMessageBox.question(
            self,
            self._catalog.t("rebuild.confirm_title"),
            text,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.start_rebuild(self._after_maintenance("rebuild.done", "rebuild.failed"))

    def _on_delete(self) -> None:
        answer = QMessageBox.question(
            self,
            self._catalog.t("delete.confirm_title"),
            self._catalog.t("delete.confirm_text"),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._vm.start_delete(self._after_maintenance("delete.done", "delete.failed"))

    def _after_maintenance(self, done_key: str, failed_key: str) -> Callable[[bool], None]:
        def show_result(ok: bool) -> None:
            self._show(done_key if ok else failed_key)

        return show_result
