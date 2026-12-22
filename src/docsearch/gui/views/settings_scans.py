"""The "Bản quét" section of the settings (M14-T16): how scanned pages and files are read.

The scanned-page mode, the scan reading resolution and the number of files read at the same time.
Every change goes to the view model; a change restarts the reader when it is saved.
"""

from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QLabel, QSpinBox, QWidget

from docsearch.domain.enums import OcrMode
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import SETTINGS_OCR_MODE, SETTINGS_QUALITY, SETTINGS_WORKERS, named
from docsearch.gui.viewmodels.settings_vm import (
    WORKERS_MAX,
    WORKERS_MIN,
    SettingsViewModel,
)
from docsearch.gui.views.settings_sections import SettingsSection, select_data

OCR_LABEL_KEYS: dict[OcrMode, str] = {
    OcrMode.INDEX_ONLY: "settings.ocr_index_only",
    OcrMode.INDEX_AND_COPY: "settings.ocr_index_copy",
    OcrMode.ON_DEMAND: "settings.ocr_on_demand",
}
DPI_MIN = 150
DPI_MAX = 400


class ScansSection(SettingsSection):
    """The scanned-page mode, the reading resolution and the files read at once."""

    def __init__(
        self,
        vm: SettingsViewModel,
        catalog: Catalog,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(catalog, parent)
        self._vm = vm
        self._build_card()
        self.finish_groups()

    # --- building -----------------------------------------------------------------------
    def _build_card(self) -> None:
        self._warning = QLabel(self)
        self._warning.setWordWrap(True)
        self._ocr_title = QLabel(self)
        self._ocr_mode = named(QComboBox(self), SETTINGS_OCR_MODE)
        for mode in OcrMode:
            self._ocr_mode.addItem("", mode)
        self._ocr_mode.currentIndexChanged.connect(self._on_ocr_changed)
        self._dpi_title = QLabel(self)
        self._dpi = named(QSpinBox(self), SETTINGS_QUALITY)
        self._dpi.setRange(DPI_MIN, DPI_MAX)
        self._dpi.valueChanged.connect(self._vm.set_dpi)
        self._workers_title = QLabel(self)
        self._workers = named(QSpinBox(self), SETTINGS_WORKERS)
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

    def reload_values(self) -> None:
        """Copy the view model's values into the widgets."""
        self._dpi.setValue(self._vm.dpi)
        self._workers.setValue(self._vm.workers)
        select_data(self._ocr_mode, self._vm.ocr_mode)

    # --- handlers ------------------------------------------------------------------------
    def _on_ocr_changed(self, index: int) -> None:
        mode = self._ocr_mode.itemData(index)
        if isinstance(mode, OcrMode):
            self._vm.set_ocr_mode(mode)
