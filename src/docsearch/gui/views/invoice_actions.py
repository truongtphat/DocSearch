"""The actions the Invoices page offers beside its list (M15-T36): the context menu of a row and the
save dialog of the Excel export. The page wires them; the view model decides what they do."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QFileDialog, QMenu, QWidget

from docsearch.gui.i18n import Catalog

ChooseFile = Callable[[QWidget], Path | None]


def ask_export_target(parent: QWidget, catalog: Catalog) -> Path | None:
    """The save dialog of the export (``*.xlsx``); None when the user cancels."""
    name, _selected_filter = QFileDialog.getSaveFileName(
        parent,
        catalog.t("invoices.export_title"),
        catalog.t("invoices.export_name"),
        catalog.t("invoices.export_filter"),
    )
    return Path(name) if name else None


class InvoiceMenu:
    """The context menu of the list: Open PDF, Open XML and Show in folder, enabled by the
    selection the page reports."""

    def __init__(self, catalog: Catalog, parent: QWidget) -> None:
        self._catalog = catalog
        self.menu = QMenu(parent)
        self.pdf = self.menu.addAction("")
        self.xml = self.menu.addAction("")
        self.folder = self.menu.addAction("")

    def apply_texts(self) -> None:
        """Set the three entries in the current language."""
        self.pdf.setText(self._catalog.t("invoices.open_pdf"))
        self.xml.setText(self._catalog.t("invoices.open_xml"))
        self.folder.setText(self._catalog.t("invoices.show_folder"))

    def show_at(
        self, position: QPoint, *, has_selection: bool, can_open_pdf: bool, is_xml: bool
    ) -> None:
        """Enable the entries the selection allows, then open the menu at ``position``."""
        self.pdf.setEnabled(can_open_pdf)
        self.xml.setEnabled(is_xml)
        self.folder.setEnabled(has_selection)
        self.menu.popup(position)
