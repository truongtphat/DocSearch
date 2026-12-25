"""Plain values the invoices view shows (M13-T10, M15-T34): one list row, totals, an XML invoice.

Each builder turns one domain value into strings the view can show as they are. Amounts are
formatted here (money text, the same as the CLI); no value is computed or summed here. A missing
text is an empty text, and the number of a row is written as the command writes it (``-`` for a
missing part). The record view is in ``invoice_record_views``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import MappingProxyType
from typing import Final

from docsearch.domain.invoice import EInvoice, InvoiceLine, Party, RateSummary
from docsearch.domain.invoice_list import InvoiceListTotals, InvoiceRow, InvoiceSource
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.domain.invoice_record import ref_of
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.invoice_text import amount_text, flag_sentence, pdf_note
from docsearch.text.amounts import format_amount

NO_CELL: Final = "-"
_SOURCE_KEYS: Final[MappingProxyType[InvoiceSource, str]] = MappingProxyType(
    {
        InvoiceSource.XML: "invoices.source_xml",
        InvoiceSource.PDF: "invoices.source_pdf",
        InvoiceSource.SCAN: "invoices.source_scan",
    }
)


def source_key_of(source: InvoiceSource) -> str:
    """The catalog key of the name of a source: XML, PDF or Scan."""
    return _SOURCE_KEYS[source]


@dataclass(frozen=True, slots=True)
class InvoiceRowView:
    """One row of the list.

    ``row_ref`` is the ref of the row (``12`` for XML, ``r12`` for a record): the identity of the
    row, never the bare ``id``. ``settled`` is False when the amount is left out of the totals;
    ``to_check`` counts the fields still to check and ``copies`` the other files of the group.
    """

    id: int
    row_ref: str
    source_key: str
    date_text: str
    number_text: str
    seller: str
    buyer: str
    total_text: str
    currency: str
    flag_count: int
    flag_badge: str
    has_pdf: bool
    settled: bool
    to_check: int
    copies: int


@dataclass(frozen=True, slots=True)
class TotalsRow:
    """The totals of one currency, as the service counted them."""

    currency: str
    count: int
    subtotal_text: str
    vat_text: str
    total_text: str
    to_check: int = 0
    copies: int = 0


@dataclass(frozen=True, slots=True)
class InvoiceListView:
    """What the list shows: one page of rows, the totals, and whether a read is running.

    ``without_currency`` counts the records with a total and no currency; they are in no totals row.
    """

    rows: tuple[InvoiceRowView, ...] = ()
    total: int = 0
    page: int = 0
    page_count: int = 1
    totals: tuple[TotalsRow, ...] = ()
    loading: bool = False
    without_currency: int = 0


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
    """One XML invoice in full, ready for the view. ``flags`` are plain sentences.

    ``ref`` is the text of the list row's ``row_ref`` (the bare id, as ``ref_of`` gives it).
    """

    id: int
    ref: str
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


def number_text_of(form: str | None, serial: str | None, number: str | None) -> str:
    """Form, serial and number with a slash; a missing part is ``-``, as the command writes it."""
    return "/".join(NO_CELL if part is None else part for part in (form, serial, number))


def _or_empty(text: str | None) -> str:
    return "" if text is None else text


def _iso_or_empty(day: date | None) -> str:
    return "" if day is None else day.isoformat()


def total_text_of(total: Decimal | None, currency: str | None) -> str:
    """The total of a row: money text; a plain decimal without a currency; empty when missing."""
    if total is None:
        return ""
    return f"{total:f}" if currency is None else format_amount(total, currency)


def row_of(row: InvoiceRow) -> InvoiceRowView:
    """The list row of one domain row (an XML invoice, a PDF or a scan record)."""
    flags = len(row.flag_codes)
    return InvoiceRowView(
        id=row.id,
        row_ref=ref_of(row),
        source_key=source_key_of(row.source),
        date_text=_iso_or_empty(row.issue_date),
        number_text=number_text_of(row.form, row.serial, row.number),
        seller=_or_empty(row.seller_name),
        buyer=_or_empty(row.buyer_name),
        total_text=total_text_of(row.total, row.currency),
        currency=_or_empty(row.currency),
        flag_count=flags,
        flag_badge="!" if flags else "",
        has_pdf=row.pdf_file_id is not None,
        settled=row.settled,
        to_check=row.check_count,
        copies=row.copies,
    )


def totals_row(totals: InvoiceListTotals) -> TotalsRow:
    """The totals row of one currency, as the service counted it."""
    cur = totals.currency
    return TotalsRow(
        currency=cur,
        count=totals.count,
        subtotal_text=format_amount(totals.subtotal, cur),
        vat_text=format_amount(totals.vat_total, cur),
        total_text=format_amount(totals.total, cur),
        to_check=totals.to_check,
        copies=totals.copies,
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
    """The whole XML invoice as the view shows it, with plain flag sentences."""
    stored = detail.stored
    inv = stored.invoice
    cur = inv.currency
    signature_note = catalog.t("invoices.signature_not_verified") if inv.signature_present else ""
    return InvoiceDetailView(
        id=stored.id,
        ref=str(stored.id),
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
