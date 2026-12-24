"""Invoice list over both sources (M15-T28): XML invoices and invoices read from PDFs and scans.

One service gives a page, the count and the totals of the combined list. The filters, periods
and sort of the M13 invoice list are reused (``filters_of``), so the XML rows of this list equal
``InvoiceService``. Every read opens a fresh connection and closes it; when no index file exists
every read is empty. The rules of the sums (settled values only, one count per group) are in the
repository. Nothing here logs: invoice text is private.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListQuery,
    InvoiceListTotalsReport,
)
from docsearch.index.db import IndexConnection
from docsearch.index.invoice_list_repository import ListFilters
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.index_reads import read_index
from docsearch.services.invoices import filters_of


class InvoiceListService:
    """Reads the combined invoice list from the index. Collaborators are injected."""

    def __init__(
        self,
        connect: Callable[[], IndexConnection],
        *,
        today: Callable[[], date],
        index_exists: Callable[[], bool],
    ) -> None:
        self._connect = connect
        self._today = today
        self._index_exists = index_exists

    def list(self, query: InvoiceListQuery) -> InvoiceListPage:
        """One page of the rows matching ``query``; empty when no index exists."""
        empty = InvoiceListPage((), 0, query.base.offset)
        return self._read(lambda uow: self._page(uow, query), empty)

    def totals(self, query: InvoiceListQuery) -> InvoiceListTotalsReport:
        """Per currency: the sums of the settled amounts and the groups to check; no paging."""
        empty = InvoiceListTotalsReport((), 0)
        return self._read(
            lambda uow: uow.invoice_lists.totals(
                self._filters(query),
                sources=query.sources,
                needs_checking=query.needs_checking,
            ),
            empty,
        )

    def _filters(self, query: InvoiceListQuery) -> ListFilters:
        return ListFilters(**filters_of(query.base, self._today()))

    def _page(self, uow: UnitOfWork, query: InvoiceListQuery) -> InvoiceListPage:
        filters = self._filters(query)
        total, items = uow.invoice_lists.page(
            filters,
            sources=query.sources,
            needs_checking=query.needs_checking,
            sort=query.base.sort,
            limit=query.base.limit,
            offset=query.base.offset,
        )
        return InvoiceListPage(items=items, total=total, offset=query.base.offset)

    def _read[T](self, action: Callable[[UnitOfWork], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        return read_index(self._connect, self._index_exists, action, empty)
