"""Finding a document record by its file path, and its copies (M15-T09, M15-T14).

The contract and the invoice services both show one record by path and list its copies; the
lookup is here once. The path match is exact first, then case-blind. Nothing here logs.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from docsearch.domain.contract_query import ContractCopy
from docsearch.domain.document_lists import StoredDocument
from docsearch.domain.enums import FileState
from docsearch.domain.models import FileRecord
from docsearch.index.unit_of_work import UnitOfWork


def _all_files(uow: UnitOfWork) -> Iterator[FileRecord]:
    """Every indexed file, one state after another, streamed (for the case-blind path match)."""
    for state in FileState:
        yield from uow.files.iter_by_state(state)


def find_file_by_path(uow: UnitOfWork, path: Path) -> FileRecord | None:
    """The indexed file of ``path``: the exact path first, then a path differing only in case."""
    exact = uow.files.get_by_path(path)
    if exact is not None:
        return exact
    wanted = str(path).casefold()
    for file in _all_files(uow):
        if str(file.path).casefold() == wanted:
            return file
    return None


def find_record_by_path(uow: UnitOfWork, path: Path) -> StoredDocument | None:
    """The record of ``path``: the exact path first, then a path differing only in case."""
    file = find_file_by_path(uow, path)
    if file is None or file.id is None:
        return None
    return uow.fields.get_by_file(file.id)


def copies_of(uow: UnitOfWork, record_id: int) -> tuple[ContractCopy, ...]:
    """The other files of the same record's copy group, by ID; a copy whose file is gone is out."""
    found: list[ContractCopy] = []
    for copy_id, file_id in uow.fields.copies_of(record_id):
        file = uow.files.get_by_id(file_id)
        if file is not None:
            found.append(ContractCopy(id=copy_id, path=file.path))
    return tuple(found)
