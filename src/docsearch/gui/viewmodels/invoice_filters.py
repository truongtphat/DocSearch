"""The invoice filters as the user types them, and their check into an ``InvoiceListQuery``.

Amounts and dates are read with the same rules as the ``invoices`` CLI: a plain decimal such as
``1000`` or ``1000.50``, and a real day written ``YYYY-MM-DD``. An empty text means no filter. A
refused value raises :class:`FilterRefusedError` with the catalog key of the message; nothing runs.
The sources to list default to the XML invoices (M15-T34): ``DEFAULT_SOURCES`` is the one place to
change that. The checks of typed values are in ``typed_filters`` (M15-T11), shared with the
contracts view.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import InvoiceListQuery, InvoiceSource
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.gui.viewmodels.typed_filters import (
    FilterRefusedError,
    amount_or_none,
    day_or_none,
    text_or_none,
)

ERROR_AMOUNT: Final = "invoices.error_amount"
ERROR_DATE: Final = "invoices.error_date"
ERROR_RANGE: Final = "invoices.error_range"
ERROR_SOURCES: Final = "invoices.error_sources"
DEFAULT_SOURCES: Final[frozenset[InvoiceSource]] = frozenset({InvoiceSource.XML})

__all__ = [
    "DEFAULT_SOURCES",
    "ERROR_AMOUNT",
    "ERROR_DATE",
    "ERROR_RANGE",
    "ERROR_SOURCES",
    "FilterRefusedError",
    "InvoiceFilterState",
    "query_of",
]


@dataclass(frozen=True, slots=True)
class InvoiceFilterState:
    """The editable filters. Text fields are as typed; empty text means no filter."""

    seller: str = ""
    buyer: str = ""
    tax_code: str = ""
    total_min: str = ""
    total_max: str = ""
    date_from: str = ""
    date_to: str = ""
    period: Period | None = None
    flagged_only: bool = False
    currency: str = ""
    sort: InvoiceSort = InvoiceSort.DATE_DESC
    sources: frozenset[InvoiceSource] = DEFAULT_SOURCES
    needs_checking: bool = False


def _base_of(state: InvoiceFilterState, page_size: int) -> InvoiceQuery:
    """The M13 part of the query: filters, sort and the first page."""
    total_min = amount_or_none(state.total_min, ERROR_AMOUNT)
    total_max = amount_or_none(state.total_max, ERROR_AMOUNT)
    date_from = day_or_none(state.date_from, ERROR_DATE)
    date_to = day_or_none(state.date_to, ERROR_DATE)
    try:
        return InvoiceQuery(
            seller=text_or_none(state.seller),
            buyer=text_or_none(state.buyer),
            tax_code=text_or_none(state.tax_code),
            total_min=total_min,
            total_max=total_max,
            period=state.period,
            date_from=date_from,
            date_to=date_to,
            flagged_only=state.flagged_only,
            currency=text_or_none(state.currency.upper()),
            sort=state.sort,
            limit=page_size,
        )
    except ValueError:
        raise FilterRefusedError(ERROR_RANGE) from None


def query_of(state: InvoiceFilterState, page_size: int) -> InvoiceListQuery:
    """The query of ``state`` (first page, ``page_size`` rows); raises ``FilterRefusedError``."""
    if not state.sources:
        raise FilterRefusedError(ERROR_SOURCES)
    base = _base_of(state, page_size)
    return InvoiceListQuery(base=base, sources=state.sources, needs_checking=state.needs_checking)
