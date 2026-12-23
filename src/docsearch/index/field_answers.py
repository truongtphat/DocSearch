"""Answers people gave to read field values (migration 0013, M15-T06).

An answer is stored with the value the person saw (``read_value``), keyed by the content hash,
so every file with the same content shares it. :func:`apply_answer` joins a stored answer to
the value read now; an answer is never applied to a value the person did not see. Answers
outlive their record and are removed by :meth:`FieldAnswerRepository.prune` only, once no
file has their hash (privacy: field values go with their file).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass

from docsearch.domain.document_fields import (
    DocumentType,
    FieldAnswer,
    FieldState,
    FieldValue,
    ReadField,
)
from docsearch.domain.document_lists import REPEATED_FIELDS
from docsearch.index.codec import from_db_time, to_db_time
from docsearch.index.field_rows import value_from_row, value_kind, value_to_text

_UPSERT = (
    "INSERT OR REPLACE INTO field_answers (content_hash, doc_type, name, position, state, "
    "answered_at, read_kind, read_value, value_kind, value) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
_SELECT_FOR_HASH = (
    "SELECT name, position, state, answered_at, read_kind, read_value, value_kind, value "
    "FROM field_answers WHERE content_hash = ? AND doc_type = ? ORDER BY name, position"
)


@dataclass(frozen=True, slots=True)
class SavedAnswer:
    """An answer as stored: the field it belongs to, the value seen and what was answered.

    Attributes:
        name: Field name.
        index: Position of a repeated field.
        read_value: The value the person saw when answering.
        answer: The answer.
    """

    name: str
    index: int
    read_value: FieldValue
    answer: FieldAnswer


def apply_answer(read: ReadField, stored: SavedAnswer) -> FieldAnswer | None:
    """The answer that applies to ``read`` now, or None when the person must be asked again.

    Confirmed: same value now gives confirmed; a different value gives corrected with the value
    the person confirmed. Corrected: always corrected with the corrected value. Rejected: same
    value gives rejected; a different value gives no answer. A stored value whose type does not
    fit the read value is ignored (None).
    """
    if type(read.value) is not type(stored.read_value):
        return None
    same = read.value == stored.read_value
    if read.name in REPEATED_FIELDS and not same:
        return None
    state = stored.answer.state
    if state is FieldState.CORRECTED:
        return stored.answer
    if state is FieldState.REJECTED:
        return stored.answer if same else None
    if same:
        return stored.answer
    return FieldAnswer(FieldState.CORRECTED, stored.answer.answered_at, stored.read_value)


class FieldAnswerRepository:
    """SQL for ``field_answers``. Values travel as parameters; nothing here logs."""

    def __init__(self, conn: sqlite3.Connection) -> None:
        self._conn = conn

    def put(
        self,
        content_hash: str,
        doc_type: DocumentType,
        key: tuple[str, int],
        read_value: FieldValue,
        answer: FieldAnswer,
    ) -> None:
        """Store (or replace) the answer to the field ``key`` of this content hash."""
        if answer.value is not None and type(answer.value) is not type(read_value):
            raise ValueError("corrected value must have the type of the value seen")
        value_cells: tuple[str | None, str | None] = (None, None)
        if answer.value is not None:
            value_cells = (value_kind(answer.value), value_to_text(answer.value))
        self._conn.execute(
            _UPSERT,
            (
                content_hash,
                doc_type.value,
                key[0],
                key[1],
                answer.state.value,
                to_db_time(answer.answered_at),
                value_kind(read_value),
                value_to_text(read_value),
                *value_cells,
            ),
        )

    def remove(self, content_hash: str, doc_type: DocumentType, key: tuple[str, int]) -> bool:
        """Delete the answer to field ``key``; False when there was none."""
        cursor = self._conn.execute(
            "DELETE FROM field_answers WHERE content_hash = ? AND doc_type = ? "
            "AND name = ? AND position = ?",
            (content_hash, doc_type.value, key[0], key[1]),
        )
        return cursor.rowcount > 0

    def for_hash(self, content_hash: str, doc_type: DocumentType) -> tuple[SavedAnswer, ...]:
        """Every answer of this content hash and document type, by field name and position."""
        rows = self._conn.execute(_SELECT_FOR_HASH, (content_hash, doc_type.value)).fetchall()
        return tuple(_saved_from_row(tuple(row)) for row in rows)

    def prune(self) -> int:
        """Delete the answers whose content hash no file has any more; returns how many.

        A removed file whose text is still kept (``removed_files``, so that a moved copy can
        reuse it) keeps its answers too; both go when that text is purged.
        """
        cursor = self._conn.execute(
            "DELETE FROM field_answers WHERE NOT EXISTS "
            "(SELECT 1 FROM files f WHERE f.hash = field_answers.content_hash) "
            "AND NOT EXISTS "
            "(SELECT 1 FROM removed_files r WHERE r.hash = field_answers.content_hash)"
        )
        return cursor.rowcount


def _saved_from_row(row: tuple[object, ...]) -> SavedAnswer:
    state = FieldState(str(row[2]))
    value: FieldValue | None = None
    if row[6] is not None:
        value = value_from_row(str(row[6]), str(row[7]))
    answer = FieldAnswer(state, from_db_time(str(row[3])), value)
    return SavedAnswer(
        name=str(row[0]),
        index=int(str(row[1])),
        read_value=value_from_row(str(row[4]), str(row[5])),
        answer=answer,
    )
