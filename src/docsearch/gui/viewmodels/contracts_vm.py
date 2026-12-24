"""The contracts screen's view model (M15-T11): filters, one page of the list, totals, one contract
in full with its fields, the answers to a field, open and export.

No Qt, no business rule and no SQL. The view model uses only the injected services (see
``contract_ports``) and the catalog; the selection, the answers and the page read live in their own
modules. Index work goes through the injected runner. A read that finishes after a newer one has
started is dropped. Failures never reach the view as exceptions: ``error``, ``filter_error`` and
``answer_error`` hold catalog keys, and a success sets ``notice``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Final

from docsearch.common.observable import Observable
from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_fields import ReadField
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded, run_now
from docsearch.gui.viewmodels.contract_answer_flow import AnswerFlow
from docsearch.gui.viewmodels.contract_filters import ContractFilterState, query_of
from docsearch.gui.viewmodels.contract_list import read_page
from docsearch.gui.viewmodels.contract_ports import (
    ContractAnswers,
    ContractOpener,
    ContractSource,
    FieldKey,
)
from docsearch.gui.viewmodels.contract_selection import ERROR_GONE, ERROR_READ, ContractSelection
from docsearch.gui.viewmodels.contract_views import ContractDetailView, ContractListView
from docsearch.gui.viewmodels.invoice_actions import ExportOutcome, export_outcome, open_error
from docsearch.gui.viewmodels.typed_filters import FilterRefusedError

PAGE_SIZE: Final = 50
NOTICE_EXPORTED: Final = "contracts.exported"
NOTICE_ANSWERED: Final = "contracts.answered"

__all__ = [
    "ERROR_GONE",
    "ERROR_READ",
    "NOTICE_ANSWERED",
    "NOTICE_EXPORTED",
    "PAGE_SIZE",
    "ContractsViewModel",
]


class ContractsViewModel:
    """The contracts screen: filters, a page of the list, totals, one selected contract, answers."""

    def __init__(
        self,
        source: ContractSource,
        answers: ContractAnswers,
        opener: ContractOpener,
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
        self._filters = ContractFilterState()
        self._filter_error: str | None = None
        self._query = ContractQuery(limit=page_size)
        self._generation = 0
        self._current = ContractListView()
        self._error: str | None = None
        self._notice: str | None = None
        self._notice_count = 0
        self._changed: Observable[None] = Observable()
        self._selection = ContractSelection(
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
            reread_detail=self._selection.load,
            notice=self._answer_notice,
            publish=self._publish,
        )

    # Properties

    @property
    def filters(self) -> ContractFilterState:
        """The filters as last typed (a refused set is kept as typed too)."""
        return self._filters

    @property
    def filter_error(self) -> str | None:
        """Catalog key of why the last filters were refused, or None."""
        return self._filter_error

    @property
    def current(self) -> ContractListView:
        """The list as the last read left it."""
        return self._current

    @property
    def selected(self) -> ContractDetailView | None:
        """The selected contract in full, or None."""
        return self._selection.view

    @property
    def selected_id(self) -> int | None:
        """The ID of the selected contract, or None."""
        return self._selection.record_id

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
        """Catalog key of the last refused answer, or None."""
        return self._flow.error

    @property
    def answer_error_key(self) -> FieldKey | None:
        """The field the refused answer was about, or None."""
        return self._flow.error_key

    def subscribe(self, callback: Callable[[], None]) -> Callable[[], None]:
        """Call ``callback`` after any of the properties changed; returns an unsubscribe."""
        return self._changed.subscribe(lambda _none: callback())

    # Filters and list

    def set_filters(self, state: ContractFilterState) -> None:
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
        """Back to the default filters: every contract, newest first."""
        self.set_filters(ContractFilterState())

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
            lambda: guarded(
                lambda: read_page(self._source, self._catalog, query, page, self._size)
            ),
            lambda result: self._apply_list(generation, result),
        )

    def _apply_list(self, generation: int, result: ContractListView | None) -> None:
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

    def select(self, record_id: int | None) -> None:
        """Load one contract in full; None clears the selection."""
        self._flow.forget()
        self._selection.select(record_id)

    def passage_of(self, key: FieldKey) -> tuple[Path, ReadField] | None:
        """The file and the read field of a field of the selected contract (M15-T26), or None."""
        field = self._selection.read_field(key)
        path = self._selection.path
        return None if field is None or path is None else (path, field)

    # Answers to a field of the selected contract (the flow is in contract_answer_flow)

    def confirm(self, key: FieldKey) -> None:
        """Use the value as read, marked confirmed."""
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

    def open_file(self) -> None:
        """Open the contract's file at page 1; a no-op without a selection."""
        if self._selection.detail is not None:
            path = self._selection.detail.path
            self._set_error(open_error(self._opener, path, in_folder=False))

    def show_in_folder(self) -> None:
        """Select the contract's file in Explorer; a no-op without a selection."""
        if self._selection.detail is not None:
            path = self._selection.detail.path
            self._set_error(open_error(self._opener, path, in_folder=True))

    def export(self, target: Path, *, overwrite: bool = False) -> None:
        """Write every contract matching the current filters (not only this page) to ``target``."""
        query = replace(self._query, offset=0)
        self._runner(
            lambda: export_outcome(self._source, query, target, overwrite=overwrite),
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
