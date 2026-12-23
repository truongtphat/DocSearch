"""SQL for the document field tables (migration 0013, M15-T06).

Every statement on ``document_records``, ``document_fields``, ``document_parties`` and
``field_reads`` lives in this package, with the answers of ``field_answers`` joined in
``field_answers.py``. Methods take and return domain values. Writes that replace a record run
on the open transaction of their connection (:class:`UnitOfWork` opens it) and never commit.
Nothing here logs: field values are private.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Mapping, Sequence
from datetime import date, datetime

from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    DocumentType,
    FieldAnswer,
    ReadField,
    RecordSource,
)
from docsearch.domain.document_lists import (
    LIST_FIELDS,
    DocumentCriteria,
    DocumentSummary,
    DocumentTotals,
    ListSort,
    ReadOutcome,
    StoredDocument,
    UnreadFile,
)
from docsearch.domain.enums import FileState
from docsearch.index import field_list_queries
from docsearch.index.codec import inserted_row_id, to_db_time
from docsearch.index.db import IndexDatabaseError, TransactionError
from docsearch.index.field_answers import FieldAnswerRepository, SavedAnswer, apply_answer
from docsearch.index.field_filters import FieldCriteria
from docsearch.index.field_rows import (
    FIELD_COLUMNS,
    ListColumns,
    PartyRow,
    columns_of,
    field_params,
    party_rows,
    read_from_row,
)

_LIST_COLUMNS = (
    "title, number, main_date, end_date, currency, value, value_minor, value_settled, check_count"
)
_INSERT_RECORD = (
    "INSERT INTO document_records (file_id, content_hash, doc_type, source, rules_version, "
    f"{_LIST_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_INSERT_FIELD = (
    f"INSERT INTO document_fields (record_id, {', '.join(FIELD_COLUMNS)}) "
    f"VALUES ({', '.join('?' for _ in range(len(FIELD_COLUMNS) + 1))})"
)
_INSERT_PARTY = (
    "INSERT INTO document_parties (record_id, position, name_key, tax_key) VALUES (?, ?, ?, ?)"
)
_SELECT_RECORD = (
    "SELECT id, file_id, content_hash, doc_type, source, rules_version FROM document_records "
    "WHERE id = ?"
)
_SELECT_FIELDS = (
    f"SELECT {', '.join(FIELD_COLUMNS)} FROM document_fields WHERE record_id = ? "
    "ORDER BY name, position"
)
_SELECT_LIST = f"SELECT {_LIST_COLUMNS} FROM document_records WHERE id = ?"
_SELECT_PARTIES = (
    "SELECT position, name_key, tax_key FROM document_parties WHERE record_id = ? ORDER BY position"
)
_UNREAD = (
    "SELECT f.id, f.hash FROM files f LEFT JOIN field_reads r ON r.file_id = f.id "
    "WHERE (f.state = ? OR (f.state = ? AND EXISTS "
    "(SELECT 1 FROM pages p WHERE p.file_id = f.id))) AND f.hash IS NOT NULL AND f.id > ? "
    "AND (r.file_id IS NULL OR r.content_hash <> f.hash OR r.rules_version < ?) "
    "ORDER BY f.id LIMIT ?"
)
_UPDATE_LIST = (
    "title = ?, number = ?, main_date = ?, end_date = ?, currency = ?, value = ?, "
    "value_minor = ?, value_settled = ?, check_count = ?"
)
_UPSERT_READ = (
    "INSERT INTO field_reads (file_id, content_hash, rules_version, outcome, reason, read_at) "
    "VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(file_id) DO UPDATE SET "
    "content_hash = excluded.content_hash, rules_version = excluded.rules_version, "
    "outcome = excluded.outcome, reason = excluded.reason, read_at = excluded.read_at"
)


class FieldRepository:
    """Rows of the document field tables. ``fold`` gives the search form of party names."""

    def __init__(self, conn: sqlite3.Connection, fold: Callable[[str], str]) -> None:
        self._conn = conn
        self._fold = fold
        self._answers = FieldAnswerRepository(conn)

    def replace_for_file(self, file_id: int, content_hash: str, record: DocumentRecord) -> int:
        """Delete the file's record (cascade) and store the new one; returns the record id.

        Only read values are stored: answers are refused (they live in ``field_answers``). The
        list columns and parties are computed from the effective values, with the answers that
        exist for ``content_hash``. Runs in the caller's transaction.
        """
        if not self._conn.in_transaction:
            raise TransactionError("field writes need an open transaction")
        if any(item.answer is not None for item in record.fields):
            raise ValueError("answers are stored apart from the read values")
        self.delete_for_file(file_id)
        effective = self._apply_answers(record, content_hash)
        fields = LIST_FIELDS.get(record.doc_type)
        columns = columns_of(effective, fields)
        parties = party_rows(effective, fields, self._fold)
        try:
            cursor = self._conn.execute(
                _INSERT_RECORD,
                (
                    file_id,
                    content_hash,
                    record.doc_type.value,
                    record.source.value,
                    record.rules_version,
                    *_list_params(columns),
                ),
            )
            record_id = inserted_row_id(cursor)
            self._conn.executemany(
                _INSERT_FIELD,
                [field_params(record_id, item.read) for item in record.fields],
            )
            self._conn.executemany(_INSERT_PARTY, _party_params(record_id, parties))
        except sqlite3.Error as exc:
            raise IndexDatabaseError("cannot store the document record") from exc
        return record_id

    def delete_for_file(self, file_id: int) -> bool:
        """Delete the record of ``file_id`` with its fields and parties; False if none."""
        cursor = self._conn.execute("DELETE FROM document_records WHERE file_id = ?", (file_id,))
        return cursor.rowcount > 0

    def get(self, record_id: int) -> StoredDocument | None:
        """The stored record with its answers applied, or None."""
        row = self._conn.execute(_SELECT_RECORD, (record_id,)).fetchone()
        if row is None:
            return None
        values = tuple(row)
        content_hash = str(values[2])
        reads = self._read_fields(int(str(values[0])))
        record = DocumentRecord(
            doc_type=DocumentType(str(values[3])),
            source=RecordSource(str(values[4])),
            rules_version=int(str(values[5])),
            fields=tuple(DocumentField(read) for read in reads),
        )
        return StoredDocument(
            id=int(str(values[0])),
            file_id=int(str(values[1])),
            content_hash=content_hash,
            record=self._apply_answers(record, content_hash),
        )

    def get_by_file(self, file_id: int) -> StoredDocument | None:
        """The stored record of ``file_id``, or None when the file has none."""
        row = self._conn.execute(
            "SELECT id FROM document_records WHERE file_id = ?", (file_id,)
        ).fetchone()
        return None if row is None else self.get(int(str(row[0])))

    def refresh(self, content_hash: str) -> int:
        """Recompute the list columns and parties of every record with this hash.

        Call it after an answer is stored or removed. Returns how many records changed.
        """
        rows = self._conn.execute(
            "SELECT id FROM document_records WHERE content_hash = ? ORDER BY id", (content_hash,)
        ).fetchall()
        return sum(1 for row in rows if self._refresh_one(int(str(row[0]))))

    def _refresh_one(self, record_id: int) -> bool:
        """Recompute one record's list columns and parties; True when either changed."""
        stored = self.get(record_id)
        if stored is None:
            return False
        record = stored.record
        fields = LIST_FIELDS.get(record.doc_type)
        columns = columns_of(record, fields)
        parties = party_rows(record, fields, self._fold)
        old_columns = self._conn.execute(_SELECT_LIST, (record_id,)).fetchone()
        old_parties = self._conn.execute(_SELECT_PARTIES, (record_id,)).fetchall()
        new_parties = [(item.position, item.name_key, item.tax_key) for item in parties]
        same_parties = [tuple(row) for row in old_parties] == new_parties
        if tuple(old_columns) == _list_params(columns) and same_parties:
            return False
        self._conn.execute(
            f"UPDATE document_records SET {_UPDATE_LIST} WHERE id = ?",
            (*_list_params(columns), record_id),
        )
        self._conn.execute("DELETE FROM document_parties WHERE record_id = ?", (record_id,))
        self._conn.executemany(_INSERT_PARTY, _party_params(record_id, parties))
        return True

    def note_read(
        self,
        *,
        file_id: int,
        content_hash: str,
        rules_version: int,
        outcome: ReadOutcome,
        reason: str | None,
        read_at: datetime,
    ) -> None:
        """Note that the file was read with these rules; one note per file, the last one wins."""
        self._conn.execute(
            _UPSERT_READ,
            (file_id, content_hash, rules_version, outcome.value, reason, to_db_time(read_at)),
        )

    def unread(self, rules_version: int, limit: int, after_id: int = 0) -> tuple[UnreadFile, ...]:
        """Indexed files to read again: no note, another hash, or an older rules version.

        A failed file counts when some of its pages have text (one page of a scan failed).
        Ordered by file id; pass the last id back as ``after_id`` to get the next page.
        """
        if limit < 1:
            raise ValueError("limit must be at least 1")
        rows = self._conn.execute(
            _UNREAD,
            (FileState.COMPLETE.value, FileState.FAILED.value, after_id, rules_version, limit),
        ).fetchall()
        return tuple(UnreadFile(int(str(row[0])), str(row[1])) for row in rows)

    def list_page(
        self, criteria: DocumentCriteria, sort: ListSort, limit: int, offset: int
    ) -> tuple[DocumentSummary, ...]:
        """One page of the list, sorted by ``sort`` with NULLs last and the id breaking ties."""
        if limit < 1 or offset < 0:
            raise ValueError("limit must be at least 1 and offset must not be negative")
        return field_list_queries.summaries(self._conn, self._sql(criteria), sort, limit, offset)

    def count(self, criteria: DocumentCriteria) -> int:
        """How many records match the criteria."""
        return field_list_queries.count(self._conn, self._sql(criteria))

    def totals(self, criteria: DocumentCriteria) -> tuple[DocumentTotals, ...]:
        """Per currency: settled count and exact sum, and how many values wait to be checked."""
        return field_list_queries.totals(self._conn, self._sql(criteria))

    def _sql(self, criteria: DocumentCriteria) -> FieldCriteria:
        return field_list_queries.sql_criteria(criteria, self._fold)

    def _read_fields(self, record_id: int) -> tuple[ReadField, ...]:
        rows = self._conn.execute(_SELECT_FIELDS, (record_id,)).fetchall()
        return tuple(read_from_row(tuple(row)) for row in rows)

    def _apply_answers(self, record: DocumentRecord, content_hash: str) -> DocumentRecord:
        """The record with the answers of ``content_hash`` applied to its read values."""
        saved = {
            (item.name, item.index): item
            for item in self._answers.for_hash(content_hash, record.doc_type)
        }
        fields = tuple(
            DocumentField(item.read, _answer_for(item.read, saved)) for item in record.fields
        )
        return DocumentRecord(record.doc_type, record.source, record.rules_version, fields)


def _answer_for(
    read: ReadField, saved: Mapping[tuple[str, int], SavedAnswer]
) -> FieldAnswer | None:
    """The answer that applies to ``read`` now, or None."""
    stored = saved.get(read.key)
    return None if stored is None else apply_answer(read, stored)


def _list_params(columns: ListColumns) -> tuple[object, ...]:
    """The list column values in the order of ``_LIST_COLUMNS``."""
    return (
        columns.title,
        columns.number,
        _day_text(columns.main_date),
        _day_text(columns.end_date),
        columns.currency,
        None if columns.value is None else str(columns.value),
        columns.value_minor,
        1 if columns.value_settled else 0,
        columns.check_count,
    )


def _party_params(record_id: int, parties: Sequence[PartyRow]) -> list[tuple[object, ...]]:
    return [(record_id, item.position, item.name_key, item.tax_key) for item in parties]


def _day_text(day: date | None) -> str | None:
    return None if day is None else day.isoformat()
