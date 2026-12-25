"""The source check boxes of the Invoices filter panel (M15-T36): XML, PDF and Scan, with a label.

A box shows whether its source is listed now. A click is handed to the panel as ``(source,
ticked)``; the panel builds the new set of sources and the view model decides what it means. Ticking
none is sent as it is: the view model refuses it and says why, and the box stays unticked. No rule
lives here.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from functools import partial
from typing import Final

from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QWidget

from docsearch.domain.invoice_list import InvoiceSource
from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import (
    INVOICE_SOURCE_PDF,
    INVOICE_SOURCE_SCAN,
    INVOICE_SOURCE_XML,
    named,
)
from docsearch.gui.views.advanced_rows import add_all, muted_label, signals_blocked

ToggleSource = Callable[[InvoiceSource, bool], None]
# The three boxes in the order they are shown, with their object names and label keys.
SOURCE_BOXES: Final[tuple[tuple[InvoiceSource, str, str], ...]] = (
    (InvoiceSource.XML, INVOICE_SOURCE_XML, "invoices.source_xml"),
    (InvoiceSource.PDF, INVOICE_SOURCE_PDF, "invoices.source_pdf"),
    (InvoiceSource.SCAN, INVOICE_SOURCE_SCAN, "invoices.source_scan"),
)


class SourceBoxes(QWidget):
    """The label "Sources" and one check box per source, in a row."""

    def __init__(
        self, catalog: Catalog, on_toggle: ToggleSource, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._label = muted_label(self)
        self._boxes: dict[InvoiceSource, QCheckBox] = {}
        for source, name, _key in SOURCE_BOXES:
            box = named(QCheckBox(self), name)
            box.toggled.connect(partial(on_toggle, source))
            self._boxes[source] = box
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        add_all(row, (self._label, *self._boxes.values()))
        row.addStretch(1)
        self.apply_texts()

    def apply_texts(self) -> None:
        """The label and the three box texts, in the language now set."""
        self._label.setText(self._catalog.t("invoices.label_sources"))
        for source, _name, key in SOURCE_BOXES:
            self._boxes[source].setText(self._catalog.t(key))

    def boxes(self) -> Mapping[InvoiceSource, QCheckBox]:
        """The check boxes by source, in keyboard order."""
        return self._boxes

    def focus_chain(self) -> list[QWidget]:
        """The three boxes in keyboard order."""
        return [self._boxes[source] for source, _name, _key in SOURCE_BOXES]

    def redraw(self, listed: frozenset[InvoiceSource]) -> None:
        """Tick the boxes of the sources listed now, without sending a change."""
        for source, box in self._boxes.items():
            with signals_blocked(box):
                box.setChecked(source in listed)
