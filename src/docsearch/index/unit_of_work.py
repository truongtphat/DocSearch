"""Unit of work: one SQLite transaction, normally one per file.

``with UnitOfWork(conn) as uow:`` starts ``BEGIN IMMEDIATE`` (the write lock is taken at
once, so a busy database fails early instead of mid-file). A clean exit commits; any
exception rolls back everything the block wrote and is re-raised unchanged.
"""

from __future__ import annotations

import functools
import sqlite3
from collections.abc import Callable
from types import TracebackType
from typing import Self

from docsearch.index.agent_repository import AgentActivityRepository, AgentClientRepository
from docsearch.index.bookkeeping import FailureRepository, RunRepository
from docsearch.index.db import IndexDatabaseError, TransactionError
from docsearch.index.field_answers import FieldAnswerRepository
from docsearch.index.field_repository import FieldRepository
from docsearch.index.invoice_list_repository import InvoiceListRepository
from docsearch.index.invoice_repository import InvoiceRepository
from docsearch.index.record_flags import RecordFlagRepository
from docsearch.index.repositories import FileRepository, PageRepository, RemovedFileRepository
from docsearch.index.saved_searches import SavedSearchRepository
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer

__all__ = ["TransactionError", "UnitOfWork"]


@functools.cache
def _default_fold() -> Callable[[str], str]:
    """Search form of party names from the shipped language packs. Built once."""
    return Normalizer(builtin_packs()).normalize_for_search


class UnitOfWork:
    """Transaction scope that exposes the repositories bound to one connection.

    ``fold`` turns party names into their search form (invoice party keys); by default it
    comes from the built-in language packs.
    """

    def __init__(self, conn: sqlite3.Connection, fold: Callable[[str], str] | None = None) -> None:
        self._conn = conn
        self.files = FileRepository(conn)
        self.pages = PageRepository(conn)
        self.removed_files = RemovedFileRepository(conn)
        self.failures = FailureRepository(conn)
        self.runs = RunRepository(conn)
        self.saved = SavedSearchRepository(conn)
        self.agents = AgentClientRepository(conn)
        self.activity = AgentActivityRepository(conn)
        party_fold = _default_fold() if fold is None else fold
        self.invoices = InvoiceRepository(conn, party_fold)
        self.invoice_lists = InvoiceListRepository(conn, party_fold)
        self.fields = FieldRepository(conn, party_fold)
        self.field_answers = FieldAnswerRepository(conn)
        self.record_flags = RecordFlagRepository(conn)

    def __enter__(self) -> Self:
        if self._conn.in_transaction:
            raise TransactionError("a transaction is already open on this connection")
        try:
            self._conn.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as exc:
            raise IndexDatabaseError("cannot start a transaction") from exc
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if exc_type is not None:
            self._rollback()
            return
        try:
            self._conn.execute("COMMIT")
        except sqlite3.Error as commit_exc:
            self._rollback()
            raise IndexDatabaseError("commit failed; the file was rolled back") from commit_exc

    def _rollback(self) -> None:
        if self._conn.in_transaction:
            self._conn.execute("ROLLBACK")
