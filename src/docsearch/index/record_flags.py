"""SQL for the failed invoice checks of PDF and scan records (migration 0016, M15-T29).

The rows are written in the transaction of the caller (:class:`UnitOfWork` opens it) and never
committed here. Flag values hold numbers and codes only. Nothing here logs.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence

from docsearch.domain.invoice import InvoiceFlag
from docsearch.index.invoice_read_rows import flags_from_rows
from docsearch.index.invoice_rows import flag_params

_DELETE = "DELETE FROM invoice_record_flags WHERE record_id = ?"
_INSERT = (
    "INSERT INTO invoice_record_flags (record_id, position, code, message_key, values_json) "
    "VALUES (?, ?, ?, ?, ?)"
)


class RecordFlagRepository:
    """The flags of the invoice records of one connection."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def replace(self, record_id: int, flags: Sequence[InvoiceFlag]) -> None:
        """Store exactly ``flags`` for the record (an empty sequence removes them all)."""
        self._conn.execute(_DELETE, (record_id,))
        if flags:
            self._conn.executemany(
                _INSERT,
                [flag_params(record_id, position, item) for position, item in enumerate(flags)],
            )

    def flags_of(self, record_id: int) -> tuple[InvoiceFlag, ...]:
        """The failed checks of one record, with their values, in check order."""
        rows = self._conn.execute(
            "SELECT code, message_key, values_json FROM invoice_record_flags "
            "WHERE record_id = ? ORDER BY position",
            (record_id,),
        ).fetchall()
        return flags_from_rows([tuple(row) for row in rows])

    def codes_of(self, record_ids: Iterable[int]) -> dict[int, tuple[str, ...]]:
        """Flag codes of the given records, in check order; a record without flags is absent."""
        ids = list(record_ids)
        if not ids:
            return {}
        marks = ", ".join("?" for _ in ids)
        rows = self._conn.execute(
            "SELECT record_id, code FROM invoice_record_flags WHERE record_id IN "
            f"({marks}) ORDER BY record_id, position",
            ids,
        ).fetchall()
        grouped: dict[int, list[str]] = {}
        for row in rows:
            grouped.setdefault(int(str(row[0])), []).append(str(row[1]))
        return {key: tuple(codes) for key, codes in grouped.items()}
