"""The Invoices tab's view model (M13-T10): filters, one page of rows, totals, selection, actions.

No Qt. The view model uses only the injected invoice source (``InvoiceService``), the file opener
(``OpenService``) and the catalog. Index work goes through the injected runner. A read that
finishes after a newer one has started is dropped. Failures never reach the view as exceptions:
``error`` and ``filter_error`` hold catalog keys, and a success sets ``notice``.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Final

from docsearch.common.observable import Observable
from docsearch.domain.invoice_query import InvoiceDetail, InvoiceQuery
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.invoice_actions import ExportOutcome, export_outcome, open_error
from docsearch.gui.viewmodels.invoice_filters import (
    FilterRefusedError,
    InvoiceFilterState,
    query_of,
)
from docsearch.gui.viewmodels.invoice_ports import InvoiceOpener, InvoiceSource
from docsearch.gui.viewmodels.invoice_views import (
    InvoiceDetailView,
    InvoiceListView,
    detail_view,
    row_of,
    totals_row,
)

PAGE_SIZE: Final = 50
ERROR_READ: Final = "invoices.error_read"
ERROR_GONE: Final = "invoices.error_gone"
NOTICE_EXPORTED: Final = "invoices.exported"


@dataclass(frozen=True, slots=True)
class _Shown:
    """The result of ``show``: None inside when the invoice no longer exists."""

    detail: InvoiceDetail | None


class InvoicesViewModel:
    """The invoices tab: filters, a page of the list, totals, one selected invoice, actions."""

    def __init__(
        self,
        source: InvoiceSource,
        opener: InvoiceOpener,
        catalog: Catalog,
        runner: Runner = run_now,
        page_size: int = PAGE_SIZE,
    ) -> None:
        self._source = source
        self._opener = opener
        self._catalog = catalog
        self._runner = runner
        self._size = page_size
        self._filters = InvoiceFilterState()
        self._filter_error: str | None = None
        self._query = InvoiceQuery(limit=page_size)
        self._generation = 0
        self._detail_generation = 0
        self._current = InvoiceListView()
        self._detail: InvoiceDetail | None = None
        self._selected: InvoiceDetailView | None = None
        self._error: str | None = None
        self._notice: str | None = None
        self._notice_count = 0
        self._changed: Observable[None] = Observable()

    @property
    def filters(self) -> InvoiceFilterState:
        """The filters as last typed (a refused set is kept as typed too)."""
        return self._filters

    @property
    def filter_error(self) -> str | None:
        """Catalog key of why the last filters were refused, or None."""
        return self._filter_error

    @property
    def current(self) -> InvoiceListView:
        """The list as the last read left it."""
        return self._current

    @property
    def selected(self) -> InvoiceDetailView | None:
        """The selected invoice in full, or None."""
        return self._selected

    @property
    def error(self) -> str | None:
        """Catalog key of the last failure, or None."""
        return self._error

    @property
    def notice(self) -> str | None:
        """Catalog key of the last success message, or None."""
        return self._notice

    @property
    def notice_count(self) -> int:
        """The ``{count}`` of :attr:`notice`."""
        return self._notice_count

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after any of the properties changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    # Filters and list

    def set_filters(self, state: InvoiceFilterState) -> None:
        """Check ``state``; a refused value sets ``filter_error`` and runs nothing."""
        self._filters = state
        try:
            query = query_of(state, self._size)
        except FilterRefusedError as exc:
            self._filter_error = exc.key
            self._publish()
            return
        self._filter_error = None
        self._query = query
        self._load(0)

    def reset_filters(self) -> None:
        """Back to the default filters: every invoice, newest first."""
        self.set_filters(InvoiceFilterState())

    def refresh(self) -> None:
        """Read the current page again."""
        self._load(self._current.page)

    def next_page(self) -> None:
        """Show the next page when there is one."""
        if self._current.page + 1 < self._current.page_count:
            self._load(self._current.page + 1)

    def previous_page(self) -> None:
        """Show the previous page when there is one."""
        if self._current.page > 0:
            self._load(self._current.page - 1)

    def _paged(self, page: int) -> InvoiceQuery:
        return replace(self._query, offset=page * self._size)

    def _load(self, page: int) -> None:
        self._generation += 1
        generation = self._generation
        self._current = replace(self._current, loading=True)
        self._publish()
        query = self._query
        self._runner(
            lambda: guarded(lambda: self._read_list(query, page)),
            lambda result: self._apply_list(generation, result),
        )

    def _read_list(self, query: InvoiceQuery, page: int) -> InvoiceListView:
        first = self._source.list(self._paged(page))
        page_count = max(1, math.ceil(first.total / self._size))
        number = min(page, page_count - 1)
        items = first.items
        if number != page:
            items = self._source.list(self._paged(number)).items
        totals = self._source.totals(replace(query, offset=0))
        return InvoiceListView(
            rows=tuple(row_of(item) for item in items),
            total=first.total,
            page=number,
            page_count=page_count,
            totals=tuple(totals_row(total) for total in totals),
        )

    def _apply_list(self, generation: int, result: InvoiceListView | None) -> None:
        if generation != self._generation:
            return
        if result is None:
            self._error = ERROR_READ
            self._current = replace(self._current, loading=False)
        else:
            self._current = replace(result, loading=False)
            if self._error == ERROR_READ:
                self._error = None
        self._publish()

    # Selection

    def select(self, invoice_id: int | None) -> None:
        """Load one invoice in full; None clears the selection."""
        self._detail_generation += 1
        generation = self._detail_generation
        if invoice_id is None:
            self._drop_selection()
            self._publish()
            return
        self._runner(
            lambda: guarded(lambda: _Shown(self._source.show(invoice_id))),
            lambda result: self._apply_detail(generation, result),
        )

    def _apply_detail(self, generation: int, result: _Shown | None) -> None:
        if generation != self._detail_generation:
            return
        if result is None:
            self._drop_selection()
            self._error = ERROR_READ
        elif result.detail is None:
            self._drop_selection()
            self._error = ERROR_GONE
            self._publish()
            self.refresh()
            return
        else:
            self._detail = result.detail
            self._selected = detail_view(result.detail, self._catalog)
            self._error = None
        self._publish()

    def _drop_selection(self) -> None:
        self._detail = None
        self._selected = None

    # Actions on the selected invoice

    def open_pdf(self) -> None:
        """Open the linked PDF at page 1; a no-op without a selection or a PDF."""
        if self._detail is None or self._detail.pdf_path is None:
            return
        self._open(self._detail.pdf_path, in_folder=False)

    def open_xml(self) -> None:
        """Open the e-invoice XML with the default app; a no-op without a selection."""
        if self._detail is not None:
            self._open(self._detail.xml_path, in_folder=False)

    def show_in_folder(self) -> None:
        """Select the XML file in Explorer; a no-op without a selection."""
        if self._detail is not None:
            self._open(self._detail.xml_path, in_folder=True)

    def _open(self, path: Path, *, in_folder: bool) -> None:
        self._set_error(open_error(self._opener, path, in_folder=in_folder))

    # Export

    def export(self, target: Path, *, overwrite: bool = False) -> None:
        """Write every invoice matching the current filters (not only this page) to ``target``."""
        query = replace(self._query, offset=0)
        self._runner(
            lambda: self._export_job(query, target, overwrite),
            self._apply_export,
        )

    def _export_job(self, query: InvoiceQuery, target: Path, overwrite: bool) -> ExportOutcome:
        return export_outcome(self._source, query, target, overwrite=overwrite)

    def _apply_export(self, result: ExportOutcome) -> None:
        if result.error is not None:
            self._notice = None
            self._error = result.error
        else:
            self._notice = NOTICE_EXPORTED
            self._notice_count = result.count
            self._error = None
        self._publish()

    # Helpers

    def _set_error(self, key: str | None) -> None:
        self._error = key
        self._publish()

    def _publish(self) -> None:
        self._changed.notify(None)
