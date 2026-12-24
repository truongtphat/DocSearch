"""Confirm, correct, reject and undo a value DocSearch read (M15-T10, D-114).

Each call is one write transaction: read the record, check it, store or remove the answer,
refresh the lists of the content hash, read the field again, commit. A refused call raises
inside the transaction, so nothing is stored. The answer keeps the time it was given and is
shared by every file with the same content. The interfaces call this service; no rule lives in
them. Nothing here logs: values are private, and no file of the user is opened.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from docsearch.common.errors import FieldAnswerCode, FieldAnswerError
from docsearch.domain.document_fields import (
    DocumentField,
    DocumentRecord,
    FieldAnswer,
    FieldState,
    FieldValue,
)
from docsearch.domain.document_lists import CURRENCY, StoredDocument
from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_values import corrected_value
from docsearch.services.invoice_record_checks import RecordChecks, renew_flags

NO_INDEX = "there is no index yet; add a folder and index it first"
UNKNOWN_RECORD = "no contract has this ID"
UNKNOWN_FIELD = "DocSearch did not read this field; fields cannot be added in this version"
READ_AGAIN = "the value was read again; look at it first"
NOTHING_TO_UNDO = "nothing to undo"

type FieldKey = tuple[str, int]
type Change = Callable[[UnitOfWork, StoredDocument, DocumentField, datetime], None]


class FieldAnswerService:
    """Writes the answers to read fields. Every collaborator is injected."""

    def __init__(
        self,
        connect: Callable[[], IndexConnection],
        *,
        index_exists: Callable[[], bool],
        now: Callable[[], datetime],
        checks: RecordChecks | None = None,
    ) -> None:
        self._connect = connect
        self._index_exists = index_exists
        self._now = now
        self._checks = RecordChecks() if checks is None else checks

    def confirm(
        self, record_id: int, key: FieldKey, *, seen: FieldValue | None = None
    ) -> DocumentField:
        """Confirm the value as read. Returns the field after the change."""
        return self._act(record_id, key, seen, _confirm)

    def correct(
        self, record_id: int, key: FieldKey, text: str, *, seen: FieldValue | None = None
    ) -> DocumentField:
        """Store ``text`` as the value in use; the same value as read counts as confirmed."""
        return self._act(record_id, key, seen, _correct(text))

    def reject(
        self, record_id: int, key: FieldKey, *, seen: FieldValue | None = None
    ) -> DocumentField:
        """Reject the value as read: it then counts nowhere."""
        return self._act(record_id, key, seen, _reject)

    def undo(self, record_id: int, key: FieldKey) -> DocumentField:
        """Remove the answer; the value as read is back in use."""
        return self._act(record_id, key, None, _undo)

    def _act(
        self, record_id: int, key: FieldKey, seen: FieldValue | None, change: Change
    ) -> DocumentField:
        if not self._index_exists():
            raise FieldAnswerError(NO_INDEX, FieldAnswerCode.NO_INDEX)
        conn = self._connect()
        try:
            return self._write(conn, record_id, key, seen, change)
        finally:
            conn.close()

    def _write(
        self,
        conn: IndexConnection,
        record_id: int,
        key: FieldKey,
        seen: FieldValue | None,
        change: Change,
    ) -> DocumentField:
        with UnitOfWork(conn) as uow:
            stored = _stored_record(uow, record_id)
            _check_seen(seen, _field_of(stored.record, key))
            change(uow, stored, _field_of(stored.record, key), self._now())
            uow.fields.refresh(stored.content_hash)
            for copy_id in uow.fields.record_ids(stored.content_hash):
                renew_flags(uow, copy_id, self._checks)
            return _field_of(_stored_record(uow, record_id).record, key)


def _stored_record(uow: UnitOfWork, record_id: int) -> StoredDocument:
    stored = uow.fields.get(record_id)
    if stored is None:
        raise FieldAnswerError(UNKNOWN_RECORD, FieldAnswerCode.UNKNOWN_RECORD)
    return stored


def _field_of(record: DocumentRecord, key: FieldKey) -> DocumentField:
    field = record.get(key[0], key[1])
    if field is None:
        raise FieldAnswerError(UNKNOWN_FIELD, FieldAnswerCode.UNKNOWN_FIELD)
    return field


def _check_seen(seen: FieldValue | None, field: DocumentField) -> None:
    """Refuse when the person saw a value other than the one read now."""
    if seen is None:
        return
    current = field.read.value
    if type(seen) is not type(current) or seen != current:
        raise FieldAnswerError(READ_AGAIN, FieldAnswerCode.READ_AGAIN)


def _put(
    uow: UnitOfWork, stored: StoredDocument, field: DocumentField, answer: FieldAnswer
) -> None:
    uow.field_answers.put(
        stored.content_hash, stored.record.doc_type, field.read.key, field.read.value, answer
    )


def _confirm(uow: UnitOfWork, stored: StoredDocument, field: DocumentField, now: datetime) -> None:
    _put(uow, stored, field, FieldAnswer(FieldState.CONFIRMED, now))


def _reject(uow: UnitOfWork, stored: StoredDocument, field: DocumentField, now: datetime) -> None:
    _put(uow, stored, field, FieldAnswer(FieldState.REJECTED, now))


def _correct(text: str) -> Change:
    """The change of a correction: the typed value, confirmed when it equals the read value."""

    def change(
        uow: UnitOfWork, stored: StoredDocument, field: DocumentField, now: datetime
    ) -> None:
        value = corrected_value(field, text, _currency_of(stored.record))
        if value == field.read.value:
            answer = FieldAnswer(FieldState.CONFIRMED, now)
        else:
            answer = FieldAnswer(FieldState.CORRECTED, now, value)
        _put(uow, stored, field, answer)

    return change


def _undo(uow: UnitOfWork, stored: StoredDocument, field: DocumentField, now: datetime) -> None:
    if field.answer is None:  # also when a stored answer no longer applies (D-116)
        raise FieldAnswerError(NOTHING_TO_UNDO, FieldAnswerCode.NOTHING_TO_UNDO)
    uow.field_answers.remove(stored.content_hash, stored.record.doc_type, field.read.key)


def _currency_of(record: DocumentRecord) -> str | None:
    """The effective currency of the record, or None when there is none."""
    field = record.get(CURRENCY)
    if field is None:
        return None
    value = field.effective
    return value if isinstance(value, str) else None
