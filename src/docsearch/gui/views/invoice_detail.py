"""The detail pane of the Invoices tab (M13-T11): one invoice in full, drawn from the view model.

Top to bottom: title, the seller and buyer blocks, the lines, the VAT rates, the totals, the total
in words, the signature note, the problems (one sentence each), the PDF note, and the buttons Open
PDF, Open XML and Show in folder. Nothing selected shows a hint. The text can be selected and
copied. Every visible text comes from the catalog; the rule for each value is in the view model.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_views import (
    InvoiceDetailView,
    ItemView,
    PartyView,
)
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.invoice_table import RowsModel

LINE_KEYS: Final = (
    "invoices.col_position",
    "invoices.col_item",
    "invoices.col_unit",
    "invoices.col_quantity",
    "invoices.col_unit_price",
    "invoices.col_amount",
)
RATE_KEYS: Final = ("invoices.col_rate", "invoices.col_taxable", "invoices.col_vat")
# Numbers sit on the right: quantity, unit price and amount of a line; taxable amount and VAT.
LINE_RIGHT: Final = frozenset({0, 3, 4, 5})
RATE_RIGHT: Final = frozenset({1, 2})
LINE_NAME_COLUMN: Final = 1
RATE_TAXABLE_COLUMN: Final = 1


def _text_label(parent: QWidget) -> QLabel:
    """A label that wraps its text and lets the user select and copy it."""
    label = QLabel(parent)
    label.setWordWrap(True)
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def _party_text(catalog: Catalog, party_key: str, party: PartyView) -> str:
    none = catalog.t("invoices.none")
    lines = [catalog.t(party_key), party.name or none]
    lines.append(f"{catalog.t('invoices.label_tax_code')}: {party.tax_code or none}")
    if party.address:
        lines.append(f"{catalog.t('invoices.field_address')}: {party.address}")
    return "\n".join(lines)


def _line_cells(item: ItemView) -> tuple[str, ...]:
    return (
        str(item.position),
        item.name,
        item.unit,
        item.quantity_text,
        item.unit_price_text,
        item.amount_text,
    )


def _grid(model: RowsModel, stretch_column: int, parent: QWidget) -> QTableView:
    """A read-only table of the detail: no selection, no focus. Every column fits its text except
    ``stretch_column`` (the name), which takes the spare width."""
    table = QTableView(parent)
    table.setModel(model)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    table.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    table.verticalHeader().setVisible(False)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(stretch_column, QHeaderView.ResizeMode.Stretch)
    return table


class InvoiceDetailPane(QScrollArea):
    """The selected invoice in full, or a hint when none is selected."""

    def __init__(
        self, vm: InvoicesViewModel, catalog: Catalog, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._vm = vm
        self._catalog = catalog
        self._shown: InvoiceDetailView | None = None
        self._lines = RowsModel(catalog, LINE_KEYS, LINE_RIGHT, self)
        self._rates = RowsModel(catalog, RATE_KEYS, RATE_RIGHT, self)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setAccessibleName(catalog.t("invoices.a11y_detail"))
        content = QWidget(self)
        self._hint = _text_label(content)
        self._hint.setProperty("role", "muted")
        self._body = QWidget(content)
        self._build_body(self._body)
        column = QVBoxLayout(content)
        column.addWidget(self._hint)
        column.addWidget(self._body)
        column.addStretch(1)
        self.setWidget(content)
        self.apply_texts()

    # --- building --------------------------------------------------------------------------
    def _build_body(self, body: QWidget) -> None:
        self.title = _text_label(body)
        self.title.setProperty("role", "title")
        self.seller = _text_label(body)
        self.buyer = _text_label(body)
        self.lines_table = _grid(self._lines, LINE_NAME_COLUMN, body)
        self.rates_table = _grid(self._rates, RATE_TAXABLE_COLUMN, body)
        self.totals = _text_label(body)
        self.words = _text_label(body)
        self.signature = _text_label(body)
        self.flags = _text_label(body)
        self.pdf_note = _text_label(body)
        self.open_pdf_button = QPushButton(body)
        self.open_xml_button = QPushButton(body)
        self.folder_button = QPushButton(body)
        self.open_pdf_button.clicked.connect(lambda _checked=False: self._vm.open_pdf())
        self.open_xml_button.clicked.connect(lambda _checked=False: self._vm.open_xml())
        self.folder_button.clicked.connect(lambda _checked=False: self._vm.show_in_folder())
        self._headings: list[tuple[QLabel, str]] = []
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(self.title)
        parties = QHBoxLayout()
        parties.addWidget(self.seller, 1)
        parties.addWidget(self.buyer, 1)
        column.addLayout(parties)
        self._section(column, body, "invoices.lines_title", self.lines_table)
        self._section(column, body, "invoices.rates_title", self.rates_table)
        self._section(column, body, "invoices.totals_title", self.totals)
        self._section(column, body, "invoices.words_title", self.words)
        column.addWidget(self.signature)
        self._section(column, body, "invoices.flags_title", self.flags)
        self._section(column, body, "invoices.pdf_title", self.pdf_note)
        buttons = QHBoxLayout()
        for button in (self.open_pdf_button, self.open_xml_button, self.folder_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        column.addLayout(buttons)

    def _section(self, column: QVBoxLayout, parent: QWidget, key: str, content: QWidget) -> None:
        """A section title (from the catalog, set by :meth:`apply_texts`) above its content."""
        heading = QLabel(parent)
        heading.setProperty("role", "title")
        self._headings.append((heading, key))
        column.addWidget(heading)
        column.addWidget(content)

    # --- texts -----------------------------------------------------------------------------
    def apply_texts(self) -> None:
        """Set the texts of the hint, the section titles and the buttons; then draw the body."""
        catalog = self._catalog
        self._hint.setText(catalog.t("invoices.detail_hint"))
        for heading, key in self._headings:
            heading.setText(catalog.t(key))
        self.open_pdf_button.setText(catalog.t("invoices.open_pdf"))
        self.open_xml_button.setText(catalog.t("invoices.open_xml"))
        self.folder_button.setText(catalog.t("invoices.show_folder"))
        self._lines.refresh_texts()
        self._rates.refresh_texts()
        self._shown = None
        self.redraw()

    # --- drawing ---------------------------------------------------------------------------
    def redraw(self) -> None:
        """Show the selected invoice (from the view model) or the hint; buttons follow it."""
        view = self._vm.selected
        self._hint.setVisible(view is None)
        self._body.setVisible(view is not None)
        self._draw_buttons(view)
        if view is not None and view != self._shown:
            self._draw_invoice(view)
        self._shown = view

    def _draw_buttons(self, view: InvoiceDetailView | None) -> None:
        self.open_pdf_button.setEnabled(view is not None and view.can_open_pdf)
        self.open_xml_button.setEnabled(view is not None)
        self.folder_button.setEnabled(view is not None)

    def _draw_invoice(self, view: InvoiceDetailView) -> None:
        catalog = self._catalog
        self._lines.set_rows([_line_cells(item) for item in view.items])
        self._rates.set_rows([(rate.rate, rate.taxable_text, rate.vat_text) for rate in view.rates])
        self.title.setText(
            catalog.t(
                "invoices.detail_title",
                kind=catalog.t(f"invoices.kind_{view.kind}"),
                number=view.number_text,
                date=view.date_text,
                currency=view.currency,
            )
        )
        self.seller.setText(_party_text(catalog, "invoices.col_seller", view.seller))
        self.buyer.setText(_party_text(catalog, "invoices.col_buyer", view.buyer))
        self.totals.setText("\n".join(_totals_lines(catalog, view)))
        self.words.setText(view.total_in_words)
        self.signature.setText(view.signature_note)
        self.signature.setVisible(bool(view.signature_note))
        flags = "\n".join(view.flags) if view.flags else catalog.t("invoices.no_problems")
        self.flags.setText(flags)
        self.pdf_note.setText(view.pdf_note)


def _totals_lines(catalog: Catalog, view: InvoiceDetailView) -> tuple[str, ...]:
    return (
        f"{catalog.t('invoices.field_subtotal')}: {view.subtotal_text}",
        f"{catalog.t('invoices.field_vat')}: {view.vat_text}",
        f"{catalog.t('invoices.field_total')}: {view.total_text}",
    )
