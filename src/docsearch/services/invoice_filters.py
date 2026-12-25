"""The M13 invoice filters as repository keywords (M13-T08; moved here in M15-T14).

Quick periods become day bounds through ``period_bounds`` with the injected ``today``; the rest of
the query passes through unchanged. Both the XML invoice service and the combined invoice list use
this mapping, so the two agree on every filter. ``services/invoices.py`` re-exports the names.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import TypedDict

from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.search.periods import period_bounds


class InvoiceFilters(TypedDict):
    """The repository keyword filters built from an :class:`InvoiceQuery`."""

    seller: str | None
    buyer: str | None
    tax_code: str | None
    date_from: date | None
    date_to: date | None
    total_min: Decimal | None
    total_max: Decimal | None
    currency: str | None
    flagged_only: bool


def _day_bounds(query: InvoiceQuery, today: date) -> tuple[date | None, date | None]:
    """Inclusive issue-date bounds: the quick period counted from ``today``, or the dates."""
    if query.period is None:
        return query.date_from, query.date_to
    return period_bounds(query.period, today)


def filters_of(query: InvoiceQuery, today: date) -> InvoiceFilters:
    """The repository keywords of ``query``; sort and paging are not filters."""
    date_from, date_to = _day_bounds(query, today)
    return InvoiceFilters(
        seller=query.seller,
        buyer=query.buyer,
        tax_code=query.tax_code,
        date_from=date_from,
        date_to=date_to,
        total_min=query.total_min,
        total_max=query.total_max,
        currency=query.currency,
        flagged_only=query.flagged_only,
    )
