"""Edges of the field pass (M15-T07): values that do not fit, kept answers, text form."""

from __future__ import annotations

import unicodedata
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from docsearch.domain.document_fields import DocumentType, ReadField
from docsearch.domain.models import RemovedFileRecord
from docsearch.fields.base import RULES_VERSION, DocumentText
from docsearch.index.migrate import open_migrated_index
from docsearch.index.repositories import RemovedFileRepository
from docsearch.services.field_pass import FieldPassCounts
from tests.unit.index.field_support import amount_read
from tests.unit.services._field_seed import (
    FakeReader,
    add_file,
    answer_count,
    open_db,
    put_answer,
    read_note,
    record_count,
    remove_file,
    run_pass,
)

REMOVED_AT = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)


class WrongTypeReader:
    """Gives an amount where the currency must be text."""

    doc_type = DocumentType.CONTRACT

    def recognise(self, doc: DocumentText) -> bool:
        return True

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        if doc.pages[0].text == "good":
            return ()
        return (amount_read("currency", Decimal("5")),)


def test_a_value_that_does_not_fit_its_field_fails_that_file_only(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    wrong = add_file(conn, "wrong.pdf", ["wrong"])
    good = add_file(conn, "good.pdf", ["good"])

    counts = run_pass(db, WrongTypeReader())

    assert counts == FieldPassCounts(read=2, records=1, failed=1)
    assert read_note(conn, wrong) == ("failed", "value_error", RULES_VERSION)
    assert read_note(conn, good) == ("record", None, RULES_VERSION)
    assert record_count(conn) == 1


def test_answers_stay_while_the_text_of_the_removed_file_is_kept(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    file_id = add_file(conn, "a.pdf", ["Contract A"])
    put_answer(conn, "hash-a.pdf", "Contract A")
    removed = RemovedFileRepository(conn)
    removed.add(RemovedFileRecord(hash="hash-a.pdf", pages=(), removed_at=REMOVED_AT))
    remove_file(conn, file_id)

    run_pass(db, FakeReader())
    kept = answer_count(conn)
    removed.purge_before(REMOVED_AT + timedelta(days=1))
    run_pass(db, FakeReader())

    assert (kept, answer_count(conn)) == (1, 0)


def test_readers_get_the_text_in_nfc(tmp_path: Path) -> None:
    db = open_db(tmp_path)
    conn = open_migrated_index(db)
    text = "Hợp đồng số 1"
    add_file(conn, "a.pdf", [unicodedata.normalize("NFD", text)])
    reader = FakeReader()

    run_pass(db, reader)

    assert reader.texts == [text]
