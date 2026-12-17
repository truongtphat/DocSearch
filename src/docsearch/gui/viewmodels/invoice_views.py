"""Plain values the invoices view shows (M13-T10): one list row, totals, and a detail in full.

Each builder turns one domain value into strings the view can show as they are. Amounts are
formatted here (money text, the same as the CLI); no value is computed or summed here.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from docsearch.domain.invoice import (
    CurrencyTotals,
    EInvoice,
    InvoiceLine,
    InvoiceSummary,
    Party,
    RateSummary,
)
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_text import amount_text, flag_sentence, pdf_note
from docsearch.text.amounts import format_amount


@dataclass(frozen=True, slots=True)
class InvoiceRow:
    """One row of the list. ``flag_badge`` is "!" when the invoice has a failed check."""

    id: int
    date_text: str
    number_text: str
    seller: str
    buyer: str
    total_text: str
    currency: str
    flag_count: int
    flag_badge: str
    has_pdf: bool


@dataclass(frozen=True, slots=True)
class TotalsRow:
    """The totals of one currency, as the service counted them."""

    currency: str
    count: int
    subtotal_text: str
    vat_text: str
    total_text: str


@dataclass(frozen=True, slots=True)
class InvoiceListView:
    """What the list shows: one page of rows, the totals, and whether a read is running."""

    rows: tuple[InvoiceRow, ...] = ()
    total: int = 0
    page: int = 0
    page_count: int = 1
    totals: tuple[TotalsRow, ...] = ()
    loading: bool = False


@dataclass(frozen=True, slots=True)
class PartyView:
    """A seller or buyer; a missing field is an empty text."""

    name: str
    tax_code: str
    address: str


@dataclass(frozen=True, slots=True)
class ItemView:
    """One item line; ``position`` is the line number in the invoice (from 1)."""

    position: int
    name: str
    unit: str
    quantity_text: str
    unit_price_text: str
    amount_text: str


@dataclass(frozen=True, slots=True)
class RateView:
    """One VAT-rate row of the tax summary."""

    rate: str
    taxable_text: str
    vat_text: str


@dataclass(frozen=True, slots=True)
class InvoiceDetailView:
    """One invoice in full, ready for the view. ``flags`` are plain sentences."""

    id: int
    kind: str
    number_text: str
    date_text: str
    currency: str
    seller: PartyView
    buyer: PartyView
    items: tuple[ItemView, ...]
    rates: tuple[RateView, ...]
    subtotal_text: str
    vat_text: str
    total_text: str
    total_in_words: str
    signed: bool
    signature_note: str
    flags: tuple[str, ...]
    pdf_note: str
    can_open_pdf: bool


def row_of(item: InvoiceSummary) -> InvoiceRow:
    """The list row of one invoice summary."""
    flags = len(item.flag_codes)
    return InvoiceRow(
        id=item.id,
        date_text=item.issue_date.isoformat(),
        number_text=f"{item.form}/{item.serial}/{item.number}",
        seller=item.seller_name,
        buyer=item.buyer_name,
        total_text=format_amount(item.total, item.currency),
        currency=item.currency,
        flag_count=flags,
        flag_badge="!" if flags else "",
        has_pdf=item.pdf_file_id is not None,
    )


def totals_row(totals: CurrencyTotals) -> TotalsRow:
    """The totals row of one currency."""
    cur = totals.currency
    return TotalsRow(
        currency=cur,
        count=totals.count,
        subtotal_text=format_amount(totals.subtotal, cur),
        vat_text=format_amount(totals.vat_total, cur),
        total_text=format_amount(totals.total, cur),
    )


def _plain(catalog: Catalog, value: Decimal | None) -> str:
    """A quantity as plain text (no currency), or the word "none"."""
    return catalog.t("invoices.none") if value is None else f"{value:f}"


def _party(party: Party) -> PartyView:
    return PartyView(
        name=party.name,
        tax_code=party.tax_code or "",
        address=party.address or "",
    )


def _item(catalog: Catalog, position: int, line: InvoiceLine, cur: str) -> ItemView:
    return ItemView(
        position=position,
        name=line.name,
        unit=line.unit or "",
        quantity_text=_plain(catalog, line.quantity),
        unit_price_text=amount_text(catalog, line.unit_price, cur),
        amount_text=amount_text(catalog, line.amount, cur),
    )


def _rate(catalog: Catalog, row: RateSummary, cur: str) -> RateView:
    return RateView(
        rate=row.vat_rate,
        taxable_text=format_amount(row.taxable_amount, cur),
        vat_text=amount_text(catalog, row.vat_amount, cur),
    )


def _items(catalog: Catalog, invoice: EInvoice) -> tuple[ItemView, ...]:
    return tuple(
        _item(catalog, position, line, invoice.currency)
        for position, line in enumerate(invoice.lines, start=1)
    )


def _rates(catalog: Catalog, invoice: EInvoice) -> tuple[RateView, ...]:
    return tuple(_rate(catalog, row, invoice.currency) for row in invoice.rate_summaries)


def detail_view(detail: InvoiceDetail, catalog: Catalog) -> InvoiceDetailView:
    """The whole invoice as the view shows it, with plain flag sentences."""
    stored = detail.stored
    inv = stored.invoice
    cur = inv.currency
    signature_note = catalog.t("invoices.signature_not_verified") if inv.signature_present else ""
    return InvoiceDetailView(
        id=stored.id,
        kind=inv.kind.value,
        number_text=f"{inv.form}/{inv.serial}/{inv.number}",
        date_text=inv.issue_date.isoformat(),
        currency=cur,
        seller=_party(inv.seller),
        buyer=_party(inv.buyer),
        items=_items(catalog, inv),
        rates=_rates(catalog, inv),
        subtotal_text=amount_text(catalog, inv.subtotal, cur),
        vat_text=amount_text(catalog, inv.vat_total, cur),
        total_text=format_amount(inv.total, cur),
        total_in_words=inv.total_in_words or "",
        signed=inv.signature_present,
        signature_note=signature_note,
        flags=tuple(flag_sentence(catalog, flag, currency=cur) for flag in stored.flags),
        pdf_note=pdf_note(catalog, stored.pdf_link),
        can_open_pdf=detail.pdf_path is not None,
    )
