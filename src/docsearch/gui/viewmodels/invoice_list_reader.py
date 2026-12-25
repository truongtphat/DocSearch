"""One page of the combined invoice list with its totals, as the invoices view reads it (M15-T34).

The page is read from the injected source; the page number is clamped when the list shrank. The
totals are read once per page, never per row. No rule lives here: the rows, the totals and their
order are the service's. The export probe (one row, to see whether anything matches) is here too.
"""

from __future__ import annotations

import math
from dataclasses import replace

from docsearch.domain.invoice_list import InvoiceListQuery
from docsearch.gui.viewmodels.invoice_ports import InvoiceListSource
from docsearch.gui.viewmodels.invoice_views import InvoiceListView, row_of, totals_row

PROBE_LIMIT = 1


def paged(query: InvoiceListQuery, page: int, size: int) -> InvoiceListQuery:
    """``query`` moved to page ``page`` of ``size`` rows."""
    return replace(query, base=replace(query.base, offset=page * size))


def unpaged(query: InvoiceListQuery) -> InvoiceListQuery:
    """``query`` from its first row (the totals do not page)."""
    return replace(query, base=replace(query.base, offset=0))


def probe_of(query: InvoiceListQuery) -> InvoiceListQuery:
    """``query`` asking for one row at most: its total says whether anything matches."""
    return replace(query, base=replace(query.base, limit=PROBE_LIMIT))


def read_page(
    source: InvoiceListSource, query: InvoiceListQuery, page: int, size: int
) -> InvoiceListView:
    """The page ``page`` of ``query`` (``size`` rows) with the totals; clamped to the last page."""
    first = source.list(paged(query, page, size))
    page_count = max(1, math.ceil(first.total / size))
    number = min(page, page_count - 1)
    items = first.items
    if number != page:
        items = source.list(paged(query, number, size)).items
    report = source.totals(unpaged(query))
    return InvoiceListView(
        rows=tuple(row_of(item) for item in items),
        total=first.total,
        page=number,
        page_count=page_count,
        totals=tuple(totals_row(line) for line in report.lines),
        without_currency=report.without_currency,
    )
