"""Invoice list over both sources (M15-T28): XML invoices and invoices read from PDFs and scans.

One service gives a page, the count and the totals of the combined list, and the detail of an XML
invoice or of one PDF or scan record (M15-T14). The filters of the M13 invoice list are reused
(``filters_of``), so the XML rows of this list equal ``InvoiceService``. Every read opens a fresh
connection and closes it; when no index file exists every read is empty. The rules of the sums
(settled values only, one count per group) are in the repository. Nothing here logs: invoice text
is private.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from pathlib import Path

from docsearch.domain.document_fields import DocumentType
from docsearch.domain.document_lists import StoredDocument
from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListQuery,
    InvoiceListTotalsReport,
)
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.domain.invoice_record import InvoiceRecordDetail
from docsearch.index.db import IndexConnection
from docsearch.index.invoice_list_repository import ListFilters
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.index_reads import read_index
from docsearch.services.invoice_details import invoice_detail
from docsearch.services.invoice_export import write_invoice_workbook
from docsearch.services.invoice_filters import filters_of
from docsearch.services.record_lookup import copies_of, find_file_by_path, find_record_by_path


def _record_detail(uow: UnitOfWork, stored: StoredDocument | None) -> InvoiceRecordDetail | None:
    """A PDF or scan record in full; None when it is no invoice, or its file or row is gone."""
    if stored is None or stored.record.doc_type is not DocumentType.INVOICE:
        return None
    file = uow.files.get_by_id(stored.file_id)
    row = uow.invoice_lists.record_row(stored.id)
    if file is None or row is None:
        return None
    return InvoiceRecordDetail(
        stored=stored,
        row=row,
        path=file.path,
        copies=copies_of(uow, stored.id),
        flags=uow.record_flags.flags_of(stored.id),
        covered_by=uow.invoice_lists.covering_invoice(stored.id),
    )


def _cover_of_file(uow: UnitOfWork, path: Path) -> int | None:
    """The XML invoice covering the indexed file of ``path``; None when no file or no cover."""
    file = find_file_by_path(uow, path)
    if file is None or file.id is None:
        return None
    return uow.invoice_lists.covering_file_invoice(file.id)


def _page_paths(uow: UnitOfWork, page: InvoiceListPage) -> InvoiceListPage:
    """The page with the paths of the files its rows name, read in one statement."""
    ids = [fid for row in page.items for fid in (row.file_id, row.pdf_file_id) if fid is not None]
    return InvoiceListPage(
        items=page.items,
        total=page.total,
        offset=page.offset,
        file_paths=uow.invoice_lists.file_paths(ids),
    )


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
        """One page of the rows matching ``query``, with their file paths; empty with no index."""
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

    def show_xml(self, invoice_id: int) -> InvoiceDetail | None:
        """One XML invoice in full, or None when no XML invoice has this id."""
        return self._read(lambda uow: invoice_detail(uow, uow.invoices.get(invoice_id)), None)

    def show_record(self, record_id: int) -> InvoiceRecordDetail | None:
        """One PDF or scan record in full; None for a contract, a missing record or file."""
        return self._read(lambda uow: _record_detail(uow, uow.fields.get(record_id)), None)

    def show_record_by_path(self, path: Path) -> InvoiceRecordDetail | None:
        """The PDF or scan record of a file path: exact match first, then case-insensitive."""
        return self._read(lambda uow: _record_detail(uow, find_record_by_path(uow, path)), None)

    def cover_of_path(self, path: Path) -> int | None:
        """The XML invoice that covers the file of ``path`` (linked, or same content), or None.

        Used for a file that has no PDF record (the field pass skips linked PDFs).
        """
        return self._read(lambda uow: _cover_of_file(uow, path), None)

    def export_xlsx(self, query: InvoiceListQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write the rows matching ``query`` to ``target``; returns the rows written.

        Raises :class:`TargetExistsError` when ``target`` exists and ``overwrite`` is False.
        """
        return write_invoice_workbook(self, query, target, overwrite=overwrite)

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
        page = InvoiceListPage(items=items, total=total, offset=query.base.offset)
        return _page_paths(uow, page)

    def _read[T](self, action: Callable[[UnitOfWork], T], empty: T) -> T:
        """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
        return read_index(self._connect, self._index_exists, action, empty)
