"""Contract service: the one place the CLI (M15-T09) and the app (M15-T11) read contracts.

Every read opens a fresh connection and closes it; when no index file exists every read is
empty. The rules live here: the filters become repository criteria (``criteria_of``), the list
columns come from the effective field values, and the parties and the appendix number come from
the record with the answers applied. Totals are the repository's: settled values only. Export is
in ``contract_export.py``. Nothing here logs: contract text is private.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import replace
from pathlib import Path

from docsearch.domain.contract_query import (
    ContractCopy,
    ContractDetail,
    ContractPage,
    ContractQuery,
    ContractRow,
)
from docsearch.domain.document_fields import DocumentRecord, DocumentType, FieldValue
from docsearch.domain.document_lists import (
    APPENDIX_OF,
    CONTRACT_LIST_FIELDS,
    DocumentCriteria,
    DocumentSummary,
    DocumentTotals,
    StoredDocument,
)
from docsearch.domain.enums import FileState
from docsearch.domain.models import FileRecord
from docsearch.index.db import IndexConnection
from docsearch.index.field_rows import columns_of
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.contract_export import write_contract_workbook
from docsearch.services.index_reads import read_index


def criteria_of(query: ContractQuery) -> DocumentCriteria:
    """The repository criteria of ``query``: contracts only; sort and paging are not criteria."""
    return DocumentCriteria(
        doc_type=DocumentType.CONTRACT,
        party=query.party,
        tax_code=query.tax_code,
        date_from=query.date_from,
        date_to=query.date_to,
        end_from=query.end_from,
        end_to=query.end_to,
        value_min=query.value_min,
        value_max=query.value_max,
        currency=query.currency,
        needs_checking=query.needs_checking,
    )


def _text_or_none(value: FieldValue | None) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _party_names(record: DocumentRecord) -> tuple[str, ...]:
    """The effective party names in index order; a rejected or blank one is left out."""
    names = (item.effective for item in record.all_of(CONTRACT_LIST_FIELDS.party_name))
    return tuple(name for name in (_text_or_none(value) for value in names) if name is not None)


def _appendix_of(record: DocumentRecord) -> str | None:
    field = record.get(APPENDIX_OF)
    return None if field is None else _text_or_none(field.effective)


def summary_of(stored: StoredDocument) -> DocumentSummary:
    """The list columns of a stored contract, from its effective values."""
    columns = columns_of(stored.record, CONTRACT_LIST_FIELDS)
    return DocumentSummary(
        id=stored.id,
        file_id=stored.file_id,
        doc_type=DocumentType.CONTRACT,
        title=columns.title,
        number=columns.number,
        main_date=columns.main_date,
        end_date=columns.end_date,
        currency=columns.currency,
        value=columns.value,
        value_settled=columns.value_settled,
        check_count=columns.check_count,
    )


def _row(stored: StoredDocument, summary: DocumentSummary, path: Path) -> ContractRow:
    return ContractRow(
        summary=summary,
        path=path,
        parties=_party_names(stored.record),
        appendix_of=_appendix_of(stored.record),
    )


def _list_row(uow: UnitOfWork, summary: DocumentSummary) -> ContractRow | None:
    """The row of a listed contract; None when its record or file vanished meanwhile."""
    stored = uow.fields.get(summary.id)
    file = uow.files.get_by_id(summary.file_id)
    if stored is None or file is None:
        return None
    return _row(stored, summary, file.path)


def _page(uow: UnitOfWork, query: ContractQuery) -> ContractPage:
    criteria = criteria_of(query)
    summaries = uow.fields.list_page(criteria, query.sort, query.limit, query.offset)
    rows = [row for row in (_list_row(uow, item) for item in summaries) if row is not None]
    return ContractPage(items=tuple(rows), total=uow.fields.count(criteria), offset=query.offset)


def _copies(uow: UnitOfWork, record_id: int) -> tuple[ContractCopy, ...]:
    """The other files of the same contract, by ID; a copy whose file is gone is left out."""
    found: list[ContractCopy] = []
    for copy_id, file_id in uow.fields.copies_of(record_id):
        file = uow.files.get_by_id(file_id)
        if file is not None:
            found.append(ContractCopy(id=copy_id, path=file.path))
    return tuple(found)


def _detail(uow: UnitOfWork, stored: StoredDocument | None) -> ContractDetail | None:
    """The contract in full; None when it is missing, not a contract, or its file is gone."""
    if stored is None or stored.record.doc_type is not DocumentType.CONTRACT:
        return None
    file = uow.files.get_by_id(stored.file_id)
    if file is None:
        return None
    copies = _copies(uow, stored.id)
    summary = replace(summary_of(stored), copies=len(copies))
    return ContractDetail(stored=stored, row=_row(stored, summary, file.path), copies=copies)


def _all_files(uow: UnitOfWork) -> Iterator[FileRecord]:
    """Every indexed file, one state after another, streamed (for the case-blind path match)."""
    for state in FileState:
        yield from uow.files.iter_by_state(state)


def _find_by_path(uow: UnitOfWork, path: Path) -> StoredDocument | None:
    """The record of ``path``: the exact path first, then a path differing only in case."""
    record = uow.files.get_by_path(path)
    if record is not None and record.id is not None:
        exact = uow.fields.get_by_file(record.id)
        if exact is not None:
            return exact
    wanted = str(path).casefold()
    for file in _all_files(uow):
        if file.id is not None and str(file.path).casefold() == wanted:
            return uow.fields.get_by_file(file.id)
    return None


class ContractService:
    """Reads contracts from the index and writes the Excel export. Collaborators are injected."""

    def __init__(
        self,
        connect: Callable[[], IndexConnection],
        *,
        index_exists: Callable[[], bool],
    ) -> None:
        self._connect = connect
        self._index_exists = index_exists

    def list(self, query: ContractQuery) -> ContractPage:
        """One page of the contracts matching ``query``; empty when no index exists."""
        return self._read(lambda uow: _page(uow, query), ContractPage((), 0, query.offset))

    def totals(self, query: ContractQuery) -> tuple[DocumentTotals, ...]:
        """Per currency: settled count and sum, and the values to check; paging is ignored."""
        return self._read(lambda uow: uow.fields.totals(criteria_of(query)), ())

    def show(self, record_id: int) -> ContractDetail | None:
        """One contract in full, or None when no contract has this id."""
        return self._read(lambda uow: _detail(uow, uow.fields.get(record_id)), None)

    def show_by_path(self, path: Path) -> ContractDetail | None:
        """The contract of a file path: exact match first, then case-insensitive."""
        return self._read(lambda uow: _detail(uow, _find_by_path(uow, path)), None)

    def export_xlsx(self, query: ContractQuery, target: Path, *, overwrite: bool = False) -> int:
        """Write the matching contracts to ``target``; returns the contracts written.

        Raises :class:`TargetExistsError` when ``target`` exists and ``overwrite`` is False.
        """
        return write_contract_workbook(self, query, target, overwrite=overwrite)

    def _read[T](self, action: Callable[[UnitOfWork], T], empty: T) -> T:
        return read_index(self._connect, self._index_exists, action, empty)
