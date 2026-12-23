"""One page of the contracts list with its totals, as the contracts view model reads it (M15-T11).

The page is read from the injected source; the page number is clamped when the list shrank. No
rule lives here: the rows, the totals and their order are the service's.
"""

from __future__ import annotations

import math
from dataclasses import replace

from docsearch.domain.contract_query import ContractQuery
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.contract_ports import ContractSource
from docsearch.gui.viewmodels.contract_views import ContractListView, row_of, totals_row


def _paged(query: ContractQuery, page: int, size: int) -> ContractQuery:
    return replace(query, offset=page * size)


def read_page(
    source: ContractSource, catalog: Catalog, query: ContractQuery, page: int, size: int
) -> ContractListView:
    """The page ``page`` of ``query`` (``size`` rows) with the totals; clamped to the last page."""
    first = source.list(_paged(query, page, size))
    page_count = max(1, math.ceil(first.total / size))
    number = min(page, page_count - 1)
    items = first.items
    if number != page:
        items = source.list(_paged(query, number, size)).items
    totals = source.totals(replace(query, offset=0))
    return ContractListView(
        rows=tuple(row_of(item, catalog) for item in items),
        total=first.total,
        page=number,
        page_count=page_count,
        totals=tuple(totals_row(total) for total in totals),
    )
