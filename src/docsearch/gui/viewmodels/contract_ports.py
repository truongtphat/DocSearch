"""The collaborators of the contracts view model (M15-T11): what it needs from the services.

Each is a protocol, so the tests pass fakes. ``ContractService``, ``FieldAnswerService`` and
``OpenService`` fit them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from docsearch.domain.contract_query import ContractDetail, ContractPage, ContractQuery
from docsearch.domain.document_fields import DocumentField, FieldValue
from docsearch.domain.document_lists import DocumentTotals

type FieldKey = tuple[str, int]


class ContractSource(Protocol):
    """The part of ``ContractService`` the contracts view uses."""

    def list(self, query: ContractQuery) -> ContractPage:
        """One page of the contracts matching ``query``."""
        ...

    def totals(self, query: ContractQuery) -> tuple[DocumentTotals, ...]:
        """Per currency: settled count and sum, and the values to check."""
        ...

    def show(self, record_id: int) -> ContractDetail | None:
        """One contract in full, or None when it is gone."""
        ...

    def export_xlsx(self, query: ContractQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write every contract matching ``query`` to ``target``; return how many."""
        ...


class ContractAnswers(Protocol):
    """The part of ``FieldAnswerService`` the contracts view uses."""

    def confirm(
        self, record_id: int, key: FieldKey, *, seen: FieldValue | None = None
    ) -> DocumentField:
        """Confirm the value as read; ``seen`` is the value on screen."""
        ...

    def correct(
        self, record_id: int, key: FieldKey, text: str, *, seen: FieldValue | None = None
    ) -> DocumentField:
        """Store ``text`` as the value in use; ``seen`` is the value on screen."""
        ...

    def reject(
        self, record_id: int, key: FieldKey, *, seen: FieldValue | None = None
    ) -> DocumentField:
        """Reject the value as read; ``seen`` is the value on screen."""
        ...

    def undo(self, record_id: int, key: FieldKey) -> DocumentField:
        """Remove the answer."""
        ...


class ContractOpener(Protocol):
    """The part of ``OpenService`` the contracts view uses."""

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> object:
        """Open ``path`` at ``page``, or select it in Explorer when ``in_folder``."""
        ...
