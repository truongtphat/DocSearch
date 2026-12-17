"""Invoice service: the one place the CLI (M13-T09) and the app (M13-T10) read e-invoices (M13-T08).

Every read opens a fresh connection and closes it; when no index file exists every read is
empty. The rules live here: quick periods become day bounds through ``period_bounds`` with the
injected ``today``, and the filters become repository keywords. Export is in
``invoice_export.py``. Nothing here logs: invoice text is private.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import TypedDict

from docsearch.domain.invoice import CurrencyTotals, StoredInvoice
from docsearch.domain.invoice_query import InvoiceDetail, InvoicePage, InvoiceQuery
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.search.periods import period_bounds
from docsearch.services.invoice_export import write_invoice_workbook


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


def _detail(uow: UnitOfWork, stored: StoredInvoice | None) -> InvoiceDetail | None:
    """The invoice with the paths of its XML and linked PDF; None when it is not stored."""
    if stored is None:
        return None
    xml = uow.files.get_by_id(stored.file_id)
    if xml is None:
        return None
    pdf = None if stored.pdf_file_id is None else uow.files.get_by_id(stored.pdf_file_id)
    return InvoiceDetail(
        stored=stored,
        xml_path=xml.path,
        pdf_path=None if pdf is None else pdf.path,
    )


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
        return self._read(lambda uow: _detail(uow, uow.invoices.get(invoice_id)), None)

    def show_by_path(self, xml_path: Path) -> InvoiceDetail | None:
        """The invoice of an XML path: exact match first, then case-insensitive."""
        return self._read(lambda uow: _detail(uow, _find_by_path(uow, xml_path)), None)

    def export_xlsx(self, query: InvoiceQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write the matching invoices to ``target``; returns the invoices written.

        Raises :class:`TargetExistsError` when ``target`` exists and ``overwrite`` is False.
        """
        return write_invoice_workbook(self, query, target, overwrite=overwrite)

    def _page(self, uow: UnitOfWork, query: InvoiceQuery) -> InvoicePage:
        criteria = filters_of(query, self._today())
        items = uow.invoices.list_page(
            **criteria, sort=query.sort, limit=query.limit, offset=query.offset
        )
        return InvoicePage(items=items, total=uow.invoices.count(**criteria), offset=query.offset)

    def _read[T](self, action: Callable[[UnitOfWork], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        if not self._index_exists():
            return empty
        conn = self._connect()
        try:
            return action(UnitOfWork(conn))
        finally:
            conn.close()
