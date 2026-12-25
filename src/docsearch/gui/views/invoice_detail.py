"""The detail pane of the Invoices tab (M13-T11): one invoice in full, drawn from the view model.

Four cards, top to bottom (M14-T13): (1) the title with its status pill, the seller and buyer
blocks and the buttons Open PDF, Open XML and Show in folder, so the buttons show without
scrolling; (2) the lines; (3) the VAT rates and the totals; (4) the total in words, the signature
note, the problems (one sentence each) and the PDF note. Nothing selected shows a hint. The text
can be selected and copied. Every visible text comes from the catalog; the rule for each value is
in the view model.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QScrollArea,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from docsearch.gui.i18n import Catalog
from docsearch.gui.theme import TOKENS
from docsearch.gui.viewmodels.invoice_views import (
    InvoiceDetailView,
    ItemView,
    PartyView,
)
from docsearch.gui.viewmodels.invoices_vm import InvoicesViewModel
from docsearch.gui.views.invoice_rows_model import RowsModel
from docsearch.gui.widgets.buttons import ActionButton, Variant
from docsearch.gui.widgets.card import Card
from docsearch.gui.widgets.pill import StatusPill, Tone
from docsearch.gui.widgets.plain_table import apply_plain_table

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
    apply_plain_table(table)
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
        self._create_widgets(body)
        self._headings: list[tuple[QLabel, str]] = []
        column = QVBoxLayout(body)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(TOKENS.gap)
        column.addWidget(self._header_card(body))
        column.addWidget(self._sections_card(body, (("invoices.lines_title", self.lines_table),)))
        column.addWidget(self._rates_card(body))
        column.addWidget(self._notes_card(body))

    def _create_widgets(self, body: QWidget) -> None:
        self.title = _text_label(body)
        self.title.setProperty("role", "title")
        self.status = StatusPill(parent=body)
        self.seller = _text_label(body)
        self.buyer = _text_label(body)
        self.lines_table = _grid(self._lines, LINE_NAME_COLUMN, body)
        self.rates_table = _grid(self._rates, RATE_TAXABLE_COLUMN, body)
        self.totals = _text_label(body)
        self.words = _text_label(body)
        self.signature = _text_label(body)
        self.flags = _text_label(body)
        self.pdf_note = _text_label(body)
        self.open_pdf_button = ActionButton(variant=Variant.PRIMARY, parent=body)
        self.open_xml_button = ActionButton(variant=Variant.SECONDARY, parent=body)
        self.folder_button = ActionButton(variant=Variant.SECONDARY, parent=body)
        self.open_pdf_button.clicked.connect(lambda _checked=False: self._vm.open_pdf())
        self.open_xml_button.clicked.connect(lambda _checked=False: self._vm.open_xml())
        self.folder_button.clicked.connect(lambda _checked=False: self._vm.show_in_folder())

    def _header_card(self, parent: QWidget) -> Card:
        """Card 1: the title with its status pill, the parties side by side, the buttons."""
        card = Card("", parent)
        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(self.status, 0, Qt.AlignmentFlag.AlignTop)
        parties = QHBoxLayout()
        parties.addWidget(self.seller, 1)
        parties.addWidget(self.buyer, 1)
        buttons = QHBoxLayout()
        for button in (self.open_pdf_button, self.open_xml_button, self.folder_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        for part in (top, parties, buttons):
            card.body().addLayout(part)
        return card

    def _rates_card(self, parent: QWidget) -> Card:
        """Card 3: the VAT rates, then the totals."""
        return self._sections_card(
            parent,
            (("invoices.rates_title", self.rates_table), ("invoices.totals_title", self.totals)),
        )

    def _notes_card(self, parent: QWidget) -> Card:
        """Card 4: the total in words, the signature note, the problems and the PDF note."""
        card = Card("", parent)
        column = card.body()
        self._section(column, parent, "invoices.words_title", self.words)
        column.addWidget(self.signature)
        self._section(column, parent, "invoices.flags_title", self.flags)
        self._section(column, parent, "invoices.pdf_title", self.pdf_note)
        return card

    def _sections_card(self, parent: QWidget, sections: Sequence[tuple[str, QWidget]]) -> Card:
        """A card with one titled section per ``(catalog key, content)`` pair."""
        card = Card("", parent)
        for key, content in sections:
            self._section(card.body(), parent, key, content)
        return card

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
        # A PDF or scan record has its own pane (M15-T36); until then the pane shows the hint.
        selected = self._vm.selected
        view = selected if isinstance(selected, InvoiceDetailView) else None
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
        self._draw_status(view)
        self.seller.setText(_party_text(catalog, "invoices.col_seller", view.seller))
        self.buyer.setText(_party_text(catalog, "invoices.col_buyer", view.buyer))
        self.totals.setText("\n".join(_totals_lines(catalog, view)))
        self.words.setText(view.total_in_words)
        self.signature.setText(view.signature_note)
        self.signature.setVisible(bool(view.signature_note))
        flags = "\n".join(view.flags) if view.flags else catalog.t("invoices.no_problems")
        self.flags.setText(flags)
        self.pdf_note.setText(view.pdf_note)

    def _draw_status(self, view: InvoiceDetailView) -> None:
        """The pill: a danger pill with the problem count, or a success pill with no problems."""
        if view.flags:
            self.status.set_tone(Tone.DANGER)
            self.status.set_text(self._catalog.t("invoices.flags_tip", count=len(view.flags)))
        else:
            self.status.set_tone(Tone.SUCCESS)
            self.status.set_text(self._catalog.t("invoices.no_problems"))


def _totals_lines(catalog: Catalog, view: InvoiceDetailView) -> tuple[str, ...]:
    return (
        f"{catalog.t('invoices.field_subtotal')}: {view.subtotal_text}",
        f"{catalog.t('invoices.field_vat')}: {view.vat_text}",
        f"{catalog.t('invoices.field_total')}: {view.total_text}",
    )
