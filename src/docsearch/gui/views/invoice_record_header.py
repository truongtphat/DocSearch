"""The header card of a PDF or scan invoice (M15-T36): one card with the title (the number), one row
with the source, the file name (its full path as tooltip) and the buttons Open file and Show in
folder, the problems as one sentence each, and the copies as one muted line "Copies: path" (one
path per line), shown only when there are copies.

The header draws the view it is given (:class:`InvoiceRecordView`) and keeps it, so a language
change redraws it. Every visible text comes from the catalog.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtWidgets import QLabel, QSizePolicy, QVBoxLayout, QWidget

from docsearch.gui.i18n import Catalog
from docsearch.gui.object_names import INVOICE_OPEN_FILE, INVOICE_SHOW_FOLDER, named
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.invoice_record_views import InvoiceRecordView
from docsearch.gui.views.contract_field_rows import labelled, wrapping_label
from docsearch.gui.views.record_pane_types import RecordHeader
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.flow_layout import FlowLayout
from docsearch.gui.widgets.name_label import NameLabel
from docsearch.gui.widgets.polish import set_properties
from docsearch.gui.widgets.text_wrap import COPY_BREAK_EVERY, breakable

COPIES_SEPARATOR: Final = "\n"
PROBLEMS_SEPARATOR: Final = "\n"


class InvoiceRecordHeader(RecordHeader[InvoiceRecordView]):
    """The title, the file row, the problems and the copies of the chosen record, in one card."""

    def __init__(self, catalog: Catalog, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._catalog = catalog
        self._view: InvoiceRecordView | None = None
        self._title = wrapping_label(self)
        self._title.setProperty("role", "title")
        self._file = NameLabel(self)
        self._source = QLabel(self)
        self._problems = wrapping_label(self)
        self._copies = wrapping_label(self)
        set_properties(self._copies, {"role": "muted"})
        # A copy's path takes the width of the pane at most: it wraps, never widens the pane.
        self._copies.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.open_file_button = named(
            ActionButton(variant=Variant.PRIMARY, parent=self), INVOICE_OPEN_FILE
        )
        self.folder_button = named(
            ActionButton(variant=Variant.SECONDARY, parent=self), INVOICE_SHOW_FOLDER
        )
        card = Card("", self)
        card.body().addWidget(self._title)
        card.body().addLayout(self._file_row())
        card.body().addWidget(self._problems)
        card.body().addWidget(self._copies)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(TOKENS.gap)
        outer.addWidget(card)
        self.apply_texts()

    def _file_row(self) -> FlowLayout:
        """The file name, the source and the two file buttons; they wrap when the pane is narrow."""
        row = FlowLayout()
        row.addWidget(self._file)
        row.addWidget(self._source)
        row.addWidget(self.open_file_button)
        row.addWidget(self.folder_button)
        return row

    # --- texts and drawing -----------------------------------------------------------------
    def apply_texts(self) -> None:
        """The button texts; then the record shown, if any, is drawn in the language now set."""
        self.open_file_button.setText(self._catalog.t("invoices.open_file"))
        self.folder_button.setText(self._catalog.t("invoices.show_folder"))
        if self._view is not None:
            self._draw(self._view)

    def show_view(self, view: InvoiceRecordView) -> None:
        """Show ``view`` (the chosen record) and keep it for a language change."""
        self._view = view
        self._draw(view)

    def _draw(self, view: InvoiceRecordView) -> None:
        catalog = self._catalog
        self._title.setText(catalog.t("invoices.record_title", number=view.number_text))
        self._file.setText(breakable(view.file_name))
        self._file.setToolTip(view.path)
        self._source.setText(
            labelled(catalog.t("contracts.label_source"), catalog.t(view.source_key))
        )
        problems = PROBLEMS_SEPARATOR.join(view.flags)
        self._problems.setVisible(bool(problems))
        self._problems.setText(problems)
        self._copies.setVisible(bool(view.copies))
        self._copies.setToolTip(COPIES_SEPARATOR.join(view.copies))
        copies = COPIES_SEPARATOR.join(
            breakable(path, every=COPY_BREAK_EVERY) for path in view.copies
        )
        self._copies.setText(labelled(catalog.t("contracts.label_copies"), copies))
