"""The selected contract of the contracts screen, read in full on the runner (M15-T11).

A read that finishes after a newer selection has started is dropped (generation number). A
contract that no longer exists clears the selection and asks the view model to read the list
again. The view model learns of failures through the ``error`` callback; nothing here raises.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from docsearch.domain.contract_query import ContractDetail
from docsearch.domain.document_fields import DocumentField, ReadField
from docsearch.gui.i18n import Catalog
from docsearch.gui.viewmodels.background import Runner, guarded
from docsearch.gui.viewmodels.contract_ports import ContractSource, FieldKey
from docsearch.gui.viewmodels.contract_views import ContractDetailView, detail_view

ERROR_READ: Final = "contracts.error_read"
ERROR_GONE: Final = "contracts.error_gone"


@dataclass(frozen=True, slots=True)
class _Shown:
    """The result of a detail read: None inside when the contract no longer exists."""

    detail: ContractDetail | None


class ContractSelection:
    """One contract at a time: its ID, the detail as read, and its view."""

    def __init__(
        self,
        source: ContractSource,
        catalog: Catalog,
        runner: Runner,
        *,
        error: Callable[[str | None], None],
        gone: Callable[[], None],
        publish: Callable[[], None],
    ) -> None:
        self._source = source
        self._catalog = catalog
        self._runner = runner
        self._error = error
        self._gone = gone
        self._publish = publish
        self._generation = 0
        self._record_id: int | None = None
        self._detail: ContractDetail | None = None
        self._view: ContractDetailView | None = None

    @property
    def record_id(self) -> int | None:
        """The ID of the selected contract, or None."""
        return self._record_id

    @property
    def detail(self) -> ContractDetail | None:
        """The selected contract as last read, or None."""
        return self._detail

    @property
    def view(self) -> ContractDetailView | None:
        """The selected contract in full, as the view shows it, or None."""
        return self._view

    def select(self, record_id: int | None) -> None:
        """Select a contract and read it; None clears the selection."""
        self._record_id = record_id
        if record_id is None:
            self._generation += 1
            self._drop()
            self._publish()
            return
        self.load(record_id)

    def load(self, record_id: int) -> None:
        """Read ``record_id`` again (it keeps the selection as it is)."""
        self._generation += 1
        generation = self._generation
        self._runner(
            lambda: guarded(lambda: _Shown(self._source.show(record_id))),
            lambda result: self._apply(generation, result),
        )

    def field(self, key: FieldKey) -> DocumentField | None:
        """The field of the selected contract as on screen; None when it is not there."""
        if self._detail is None or self._detail.stored.id != self._record_id:
            return None
        return self._detail.stored.record.get(key[0], key[1])

    def read_field(self, key: FieldKey) -> ReadField | None:
        """The read field behind the field as on screen, or None (the passage pane, M15-T26)."""
        field = self.field(key)
        return None if field is None else field.read

    @property
    def path(self) -> Path | None:
        """The file of the selected contract as last read, or None."""
        if self._detail is None or self._detail.stored.id != self._record_id:
            return None
        return self._detail.path

    def _apply(self, generation: int, result: _Shown | None) -> None:
        if generation != self._generation:
            return
        if result is None:
            self._drop()
            self._error(ERROR_READ)
        elif result.detail is None:
            self._drop()
            self._error(ERROR_GONE)
            self._publish()
            self._gone()
            return
        else:
            self._detail = result.detail
            self._view = detail_view(result.detail, self._catalog)
            self._error(None)
        self._publish()

    def _drop(self) -> None:
        self._record_id = None
        self._detail = None
        self._view = None
