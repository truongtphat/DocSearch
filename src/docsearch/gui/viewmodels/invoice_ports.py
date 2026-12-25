"""The collaborators of the invoices view model (M13-T10, M15-T34): what it needs from the services.

Each is a protocol, so the tests pass fakes. ``InvoiceListService`` and ``OpenService`` fit them;
the answers are the ``ContractAnswers`` of the contracts (records are answered by record id).
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from docsearch.domain.invoice_list import InvoiceListPage, InvoiceListQuery, InvoiceListTotalsReport
from docsearch.domain.invoice_query import InvoiceDetail
from docsearch.domain.invoice_record import InvoiceRecordDetail


class InvoiceListSource(Protocol):
    """The part of ``InvoiceListService`` the invoices view uses."""

    def list(self, query: InvoiceListQuery) -> InvoiceListPage:
        """One page of the rows matching ``query``, over the sources it names."""
        ...

    def totals(self, query: InvoiceListQuery) -> InvoiceListTotalsReport:
        """Per currency: the sums and the groups to check; no paging."""
        ...

    def show_xml(self, invoice_id: int) -> InvoiceDetail | None:
        """One XML invoice in full, or None when it is gone."""
        ...

    def show_record(self, record_id: int) -> InvoiceRecordDetail | None:
        """One PDF or scan record in full, or None when it is gone."""
        ...

    def export_xlsx(self, query: InvoiceListQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write every row matching ``query`` to ``target``; return how many."""
        ...


class InvoiceOpener(Protocol):
    """The part of ``OpenService`` the invoices view uses."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        """Open ``path`` at ``page``, or select it in Explorer when ``in_folder``."""
        ...
