"""The Invoices tab's view model (M13-T10, M15-T34): filters, a page of XML and record rows, totals,
selection, answers and actions. No Qt. The page read, the selection and the answer flow live in
their own modules. Index work goes through the injected runner; a read that a newer one has
overtaken is dropped. Failures never reach the view as exceptions: they become catalog keys.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Final

from docsearch.common.observable import Observable
from docsearch.domain.document_fields import ReadField
from docsearch.domain.invoice_list import InvoiceListQuery
from docsearch.domain.invoice_record import InvoiceRef
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.contract_answer_flow import AnswerFlow
from docsearch.gui.viewmodels.contract_ports import ContractAnswers, FieldKey
from docsearch.gui.viewmodels.invoice_actions import ExportOutcome, export_outcome, open_error
from docsearch.gui.viewmodels.invoice_filters import InvoiceFilterState, query_of
from docsearch.gui.viewmodels.invoice_list_reader import probe_of, read_page, unpaged
from docsearch.gui.viewmodels.invoice_ports import InvoiceListSource, InvoiceOpener
from docsearch.gui.viewmodels.invoice_selection import (
    ERROR_READ,
    InvoiceSelection,
    InvoiceViewAny,
    folder_path_of,
    pdf_path_of,
    xml_path_of,
)
from docsearch.gui.viewmodels.invoice_text import invoice_answer_key
from docsearch.gui.viewmodels.invoice_views import InvoiceListView
from docsearch.gui.viewmodels.typed_filters import FilterRefusedError

PAGE_SIZE: Final = 50
NOTICE_EXPORTED: Final = "invoices.exported"
NOTICE_ANSWERED: Final = "invoices.answered"


class InvoicesViewModel:
    """The invoices tab: filters, a page of the list, totals, one selected invoice, answers."""

    def __init__(
        self,
        source: InvoiceListSource,
        answers: ContractAnswers,
        opener: InvoiceOpener,
        catalog: Catalog,
        *,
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
        self._query: InvoiceListQuery = query_of(self._filters, page_size)
        self._generation = 0
        self._current = InvoiceListView()
        self._error: str | None = None
        self._notice: str | None = None
        self._notice_count = 0
        self._changed: Observable[None] = Observable()
        self._selection = InvoiceSelection(
            source,
            catalog,
            runner,
            error=self._set_selection_error,
            gone=self.refresh,
            publish=self._publish,
        )
        self._flow = AnswerFlow(
            answers,
            runner,
            field_of=self._selection.field,
            selected_id=lambda: self._selection.record_id,
            reread_list=lambda: self._load(self._current.page),
            reread_detail=self._selection.load_record,
            notice=self._answer_notice,
            publish=self._publish,
        )

    # Properties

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
    def selected(self) -> InvoiceViewAny | None:
        """The selected invoice in full (an XML invoice or a record), or None."""
        return self._selection.view

    @property
    def selected_ref(self) -> InvoiceRef | None:
        """The ref of the selected invoice (``12`` or ``r12``), or None."""
        return self._selection.ref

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

    @property
    def answering(self) -> bool:
        """True while an answer runs; a second answer is ignored meanwhile."""
        return self._flow.answering

    @property
    def answer_text(self) -> str:
        """The value typed for a correction that was refused; kept until one works."""
        return self._flow.text

    @property
    def answer_error(self) -> str | None:
        """Catalog key of the last refused answer (the invoice text of it), or None."""
        return invoice_answer_key(self._flow.error)

    @property
    def answer_error_key(self) -> FieldKey | None:
        """The field the refused answer was about, or None."""
        return self._flow.error_key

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
        """Back to the default filters: every invoice of the default sources, newest first."""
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

    def _load(self, page: int) -> None:
        self._generation += 1
        generation = self._generation
        self._current = replace(self._current, loading=True)
        self._publish()
        query = self._query
        self._runner(
            lambda: guarded(lambda: read_page(self._source, query, page, self._size)),
            lambda result: self._apply_list(generation, result),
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

    def select(self, ref: InvoiceRef | None) -> None:
        """Load one invoice in full (``ref``: XML or record); None clears the selection."""
        self._flow.forget()
        self._selection.select(ref)

    def passage_of(self, key: FieldKey) -> tuple[Path, ReadField] | None:
        """The file and the read field of a field of the selected record, or None (M15-T26)."""
        field = self._selection.read_field(key)
        path = self._selection.path
        return None if field is None or path is None else (path, field)

    # Answers to a field of the selected record (the flow is in contract_answer_flow)

    def confirm(self, key: FieldKey) -> None:
        """Use the value as read, marked confirmed; a no-op for an XML invoice."""
        self._flow.confirm(key)

    def correct(self, key: FieldKey, text: str) -> None:
        """Store ``text`` as the value in use; a refusal keeps ``text`` for the person to fix."""
        self._flow.correct(key, text)

    def reject(self, key: FieldKey) -> None:
        """Reject the value as read: it then counts nowhere."""
        self._flow.reject(key)

    def undo(self, key: FieldKey) -> None:
        """Remove the answer: the value as read is in use again."""
        self._flow.undo(key)

    def _answer_notice(self, saved: bool) -> None:
        self._notice = NOTICE_ANSWERED if saved else None
        self._notice_count = 0

    # Open and export

    def open_pdf(self) -> None:
        """Open the linked PDF (or the record's file) at page 1; a no-op without one."""
        self._open_path(pdf_path_of(self._selection.detail), in_folder=False)

    def open_xml(self) -> None:
        """Open the e-invoice XML with the default app; a no-op without an XML selection."""
        self._open_path(xml_path_of(self._selection.detail), in_folder=False)

    def show_in_folder(self) -> None:
        """Select the file of the selection in Explorer; a no-op without a selection."""
        self._open_path(folder_path_of(self._selection.detail), in_folder=True)

    def _open_path(self, path: Path | None, *, in_folder: bool) -> None:
        if path is not None:
            self._set_error(open_error(self._opener, path, in_folder=in_folder))

    def export(self, target: Path, *, overwrite: bool = False) -> None:
        """Write every invoice matching the current filters (not only this page) to ``target``."""
        query = unpaged(self._query)
        self._runner(
            lambda: export_outcome(
                self._source, query, target, overwrite=overwrite, probe=probe_of
            ),
            self._apply_export,
        )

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

    def _set_selection_error(self, key: str | None) -> None:
        self._error = key

    def _set_error(self, key: str | None) -> None:
        self._error = key
        self._publish()

    def _publish(self) -> None:
        self._changed.notify(None)
