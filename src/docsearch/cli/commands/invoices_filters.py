"""The options of the ``invoices`` commands and their checks (M13-T09).

The options are plain values as typed. ``build_query`` turns them into an ``InvoiceQuery``, which
checks its own rules; a value it refuses, or an amount that is not a plain decimal or a date that
is not a real day, is a usage error (exit 2) with a plain message. No rule lives here.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from docsearch.cli.commands.filter_values import parse_amount, parse_day, usage_error
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import ALL_SOURCES, InvoiceListQuery, InvoiceSource
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period

# ``usage_error`` moved to filter_values (M15-T09); it stays importable from here.
__all__ = [
    "DEFAULT_LIMIT",
    "MAX_LIMIT",
    "SORT_BY_CHOICE",
    "Filters",
    "SortChoice",
    "build_query",
    "usage_error",
]

DEFAULT_LIMIT = 50
MAX_LIMIT = 1000


class SortChoice(StrEnum):
    """The ``--sort`` values; each maps to one ``InvoiceSort``."""

    DATE_DESC = "date-desc"
    DATE_ASC = "date-asc"
    TOTAL_DESC = "total-desc"
    TOTAL_ASC = "total-asc"
    SELLER = "seller"


SORT_BY_CHOICE: dict[SortChoice, InvoiceSort] = {
    SortChoice.DATE_DESC: InvoiceSort.DATE_DESC,
    SortChoice.DATE_ASC: InvoiceSort.DATE_ASC,
    SortChoice.TOTAL_DESC: InvoiceSort.TOTAL_DESC,
    SortChoice.TOTAL_ASC: InvoiceSort.TOTAL_ASC,
    SortChoice.SELLER: InvoiceSort.SELLER_ASC,
}


@dataclass(frozen=True, slots=True)
class Filters:
    """The filter, sort, source and paging options as typed on the command line.

    ``sources`` is the ``--source`` choice (all sources by default); ``needs_checking`` is
    ``--needs-checking`` (only PDF and scan records with a field still to check).
    """

    seller: str | None
    buyer: str | None
    tax_code: str | None
    minimum: str | None
    maximum: str | None
    period: Period | None
    date_from: str | None
    date_to: str | None
    flagged: bool
    currency: str | None
    sort: SortChoice
    limit: int
    offset: int
    sources: frozenset[InvoiceSource] = ALL_SOURCES
    needs_checking: bool = False


def build_query(filters: Filters) -> InvoiceListQuery:
    """The ``InvoiceListQuery`` of the options; a refused value is a usage error (exit 2)."""
    try:
        base = InvoiceQuery(
            seller=filters.seller,
            buyer=filters.buyer,
            tax_code=filters.tax_code,
            total_min=parse_amount(filters.minimum, "--min"),
            total_max=parse_amount(filters.maximum, "--max"),
            period=filters.period,
            date_from=parse_day(filters.date_from, "--from"),
            date_to=parse_day(filters.date_to, "--to"),
            flagged_only=filters.flagged,
            currency=filters.currency,
            sort=SORT_BY_CHOICE[filters.sort],
            limit=filters.limit,
            offset=filters.offset,
        )
        return InvoiceListQuery(
            base=base, sources=filters.sources, needs_checking=filters.needs_checking
        )
    except ValueError as exc:
        usage_error(str(exc))
