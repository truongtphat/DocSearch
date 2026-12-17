"""Query, page and detail values of the invoice service (M13-T08).

``InvoiceQuery`` checks its own rules when it is built, so every layer that receives one can
rely on them. Amounts stay ``Decimal``; dates are calendar days.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from pathlib import Path

from docsearch.domain.invoice import InvoiceSort, InvoiceSummary, StoredInvoice
from docsearch.domain.search_spec import Period

MIN_LIMIT = 1
MAX_LIMIT = 1000


def _check_dates(period: Period | None, date_from: date | None, date_to: date | None) -> None:
    if period is not None and (date_from is not None or date_to is not None):
        raise ValueError("a quick period and explicit dates cannot be combined")
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ValueError("date_from is after date_to")


def _check_totals(total_min: Decimal | None, total_max: Decimal | None) -> None:
    for amount in (total_min, total_max):
        if amount is not None and not amount.is_finite():
            raise ValueError("totals must be finite numbers")
    if total_min is not None and total_max is not None and total_min > total_max:
        raise ValueError("total_min is above total_max")


def _check_paging(limit: int, offset: int) -> None:
    if not MIN_LIMIT <= limit <= MAX_LIMIT:
        raise ValueError(f"limit must be between {MIN_LIMIT} and {MAX_LIMIT}")
    if offset < 0:
        raise ValueError("offset must not be negative")


@dataclass(frozen=True, slots=True)
class InvoiceQuery:
    """Filters, sort and paging of an invoice list.

    Attributes:
        seller: Part of the seller name; accents and case are ignored.
        buyer: Part of the buyer name; accents and case are ignored.
        tax_code: Seller or buyer tax code; spaces are ignored.
        total_min: Lowest total, inclusive.
        total_max: Highest total, inclusive.
        period: Quick period on the issue date (exclusive with the explicit dates).
        date_from: First issue date, inclusive.
        date_to: Last issue date, inclusive.
        flagged_only: Only invoices with at least one failed check.
        currency: Currency code, e.g. "USD".
        sort: Order of the list.
        limit: Rows per page, 1 to 1000.
        offset: Rows to skip, zero or more.
    """

    seller: str | None = None
    buyer: str | None = None
    tax_code: str | None = None
    total_min: Decimal | None = None
    total_max: Decimal | None = None
    period: Period | None = None
    date_from: date | None = None
    date_to: date | None = None
    flagged_only: bool = False
    currency: str | None = None
    sort: InvoiceSort = InvoiceSort.DATE_DESC
    limit: int = 100
    offset: int = 0

    def __post_init__(self) -> None:
        _check_dates(self.period, self.date_from, self.date_to)
        _check_totals(self.total_min, self.total_max)
        _check_paging(self.limit, self.offset)


@dataclass(frozen=True, slots=True)
class InvoicePage:
    """One page of an invoice list.

    Attributes:
        items: The rows of this page, in sort order.
        total: How many invoices match the filters (not only this page).
        offset: The offset this page starts at.
    """

    items: tuple[InvoiceSummary, ...]
    total: int
    offset: int


@dataclass(frozen=True, slots=True)
class InvoiceDetail:
    """One invoice in full, with the paths of its files.

    Attributes:
        stored: The invoice with its lines, rates and flags.
        xml_path: Path of the e-invoice XML file.
        pdf_path: Path of the linked PDF, or None when no single PDF is linked.
    """

    stored: StoredInvoice
    xml_path: Path
    pdf_path: Path | None
