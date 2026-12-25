"""The combined invoice list: e-invoices (XML) and invoices read from PDFs and scans (M15-T28).

``InvoiceListQuery`` wraps the M13 ``InvoiceQuery`` (same filters, sort and paging) and adds the
sources to list and the ``needs_checking`` filter. Rows and totals are plain values. ``id`` is
unique only together with ``source``. Amounts stay ``Decimal``; a missing value is None.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum
from pathlib import Path

from docsearch.domain.invoice_query import InvoiceQuery


class InvoiceSource(StrEnum):
    """Where an invoice row comes from. ``pdf`` and ``scan`` are records of the field pass."""

    XML = "xml"
    PDF = "pdf"
    SCAN = "scan"


ALL_SOURCES: frozenset[InvoiceSource] = frozenset(InvoiceSource)


@dataclass(frozen=True, slots=True)
class InvoiceListQuery:
    """What to list: the M13 filters, sort and paging, the sources and the checking filter.

    Attributes:
        base: Filters, sort and paging, as the M13 invoice list.
        sources: The sources to list; empty is refused.
        needs_checking: Only PDF and scan records with a field still to check (XML rows are left
            out).
    """

    base: InvoiceQuery
    sources: frozenset[InvoiceSource] = ALL_SOURCES
    needs_checking: bool = False

    def __post_init__(self) -> None:
        if not self.sources:
            raise ValueError("sources must not be empty")


@dataclass(frozen=True, slots=True)
class InvoiceRow:
    """One row of the combined list.

    Attributes:
        source: XML, PDF or scan.
        id: The invoice id (XML) or the document record id (PDF, scan).
        file_id: The file of the row: the XML, or the PDF or scan.
        settled: True when the amounts may enter a total (XML always; a PDF record when its
            identity and amounts are settled and its seller tax code is settled).
        check_count: Fields still to check (PDF and scan); 0 for XML.
        copies: Other records of the same copy group (PDF and scan); 0 for XML.
        flag_codes: Failed invoice checks, in check order (XML rows, and PDF and scan rows of
            the page, M15-T29).
        pdf_file_id: The PDF linked to an XML invoice, or the file itself for a PDF or scan.
    """

    source: InvoiceSource
    id: int
    file_id: int
    form: str | None
    serial: str | None
    number: str | None
    issue_date: date | None
    seller_name: str | None
    seller_tax_code: str | None
    buyer_name: str | None
    buyer_tax_code: str | None
    currency: str | None
    subtotal: Decimal | None
    vat_total: Decimal | None
    total: Decimal | None
    settled: bool
    check_count: int = 0
    copies: int = 0
    flag_codes: tuple[str, ...] = ()
    pdf_file_id: int | None = None


@dataclass(frozen=True, slots=True)
class InvoiceListPage:
    """One page of the combined list.

    Attributes:
        items: The rows of this page, in sort order.
        total: How many rows match the query (not only this page).
        offset: The offset this page starts at.
        file_paths: Paths of the files the rows name (their XML, PDF or scan), by file id.
    """

    items: tuple[InvoiceRow, ...]
    total: int
    offset: int
    file_paths: Mapping[int, Path] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class InvoiceListTotals:
    """Totals of one currency over both sources.

    Attributes:
        currency: Currency code.
        count: Invoices whose amounts are in the sums (each XML invoice; each PDF group once).
        subtotal, vat_total, total: Exact sums of the settled amounts; a missing one adds zero.
        to_check: Groups of PDF or scan records with an amount that is not settled (not summed).
        copies: Records left out of the sums because another record of their group is counted.
    """

    currency: str
    count: int
    subtotal: Decimal
    vat_total: Decimal
    total: Decimal
    to_check: int
    copies: int


@dataclass(frozen=True, slots=True)
class InvoiceListTotalsReport:
    """The totals per currency, and how many records have a total but no currency.

    Attributes:
        lines: One line per currency seen, sorted by code.
        without_currency: Matching PDF or scan records with a total and no currency; they are in
            no currency line.
    """

    lines: tuple[InvoiceListTotals, ...]
    without_currency: int
