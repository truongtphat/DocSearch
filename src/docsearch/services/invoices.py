"""Invoice service: the one place the CLI (M13-T09) and the app (M13-T10) read e-invoices (M13-T08).

Every read opens a fresh connection and closes it; when no index file exists every read is
empty. The filters become repository keywords in ``invoice_filters.py``. Export goes through the
combined invoice list (``invoice_list.py``) with the XML rows only. Nothing here logs: invoice
text is private.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

from docsearch.domain.invoice import CurrencyTotals, StoredInvoice
from docsearch.domain.invoice_list import InvoiceListQuery, InvoiceSource
from docsearch.domain.invoice_query import InvoiceDetail, InvoicePage, InvoiceQuery
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.index_reads import read_index
from docsearch.services.invoice_details import invoice_detail
from docsearch.services.invoice_filters import InvoiceFilters, filters_of
from docsearch.services.invoice_list import InvoiceListService

XML_ONLY = frozenset({InvoiceSource.XML})

__all__ = ["InvoiceFilters", "InvoiceService", "filters_of"]


def _find_by_path(uow: UnitOfWork, xml_path: Path) -> StoredInvoice | None:
    """The invoice of ``xml_path``: the exact path first, then a path differing only in case."""
    record = uow.files.get_by_path(xml_path)
    if record is not None and record.id is not None:
        exact = uow.invoices.get_by_file(record.id)
        if exact is not None:
            return exact
    wanted = str(xml_path).casefold()
    for invoice_id, _file_id, path, _serial, _number, _key in uow.invoices.iter_in_folder(
        xml_path.parent
    ):
        if str(path).casefold() == wanted:
            return uow.invoices.get(invoice_id)
    return None


class InvoiceService:
    """Reads invoices from the index and writes the Excel export. Collaborators are injected."""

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

    def list(self, query: InvoiceQuery) -> InvoicePage:
        """One page of the invoices matching ``query``; empty when no index exists."""
        return self._read(lambda uow: self._page(uow, query), InvoicePage((), 0, query.offset))

    def totals(self, query: InvoiceQuery) -> tuple[CurrencyTotals, ...]:
        """Count and sums per currency of the matching invoices; sort and paging are ignored."""
        return self._read(lambda uow: uow.invoices.totals(**filters_of(query, self._today())), ())

    def show(self, invoice_id: int) -> InvoiceDetail | None:
        """One invoice in full, or None when no invoice has this id."""
        return self._read(lambda uow: invoice_detail(uow, uow.invoices.get(invoice_id)), None)

    def show_by_path(self, xml_path: Path) -> InvoiceDetail | None:
        """The invoice of an XML path: exact match first, then case-insensitive."""
        return self._read(lambda uow: invoice_detail(uow, _find_by_path(uow, xml_path)), None)

    def export_xlsx(self, query: InvoiceQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write the matching XML invoices to ``target``; returns the invoices written.

        Raises :class:`TargetExistsError` when ``target`` exists and ``overwrite`` is False.
        """
        lists = InvoiceListService(
            self._connect, today=self._today, index_exists=self._index_exists
        )
        return lists.export_xlsx(
            InvoiceListQuery(base=query, sources=XML_ONLY), target, overwrite=overwrite
        )

    def _page(self, uow: UnitOfWork, query: InvoiceQuery) -> InvoicePage:
        criteria = filters_of(query, self._today())
        items = uow.invoices.list_page(
            **criteria, sort=query.sort, limit=query.limit, offset=query.offset
        )
        return InvoicePage(items=items, total=uow.invoices.count(**criteria), offset=query.offset)

    def _read[T](self, action: Callable[[UnitOfWork], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        return read_index(self._connect, self._index_exists, action, empty)
