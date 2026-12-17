"""The collaborators of the invoices view model (M13-T10): what it needs from the services.

Both are protocols, so the tests pass fakes. ``InvoiceService`` and ``OpenService`` fit them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from docsearch.domain.invoice import CurrencyTotals
from docsearch.domain.invoice_query import InvoiceDetail, InvoicePage, InvoiceQuery


class InvoiceSource(Protocol):
    """The part of ``InvoiceService`` the invoices view uses."""

    def list(self, query: InvoiceQuery) -> InvoicePage:
        """One page of the invoices matching ``query``."""
        ...

    def totals(self, query: InvoiceQuery) -> tuple[CurrencyTotals, ...]:
        """Count and sums per currency of the matching invoices."""
        ...

    def show(self, invoice_id: int) -> InvoiceDetail | None:
        """One invoice in full, or None when it is gone."""
        ...

    def export_xlsx(self, query: InvoiceQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write every invoice matching ``query`` to ``target``; return how many."""
        ...


class InvoiceOpener(Protocol):
    """The part of ``OpenService`` the invoices view uses."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        """Open ``path`` at ``page``, or select it in Explorer when ``in_folder``."""
        ...
