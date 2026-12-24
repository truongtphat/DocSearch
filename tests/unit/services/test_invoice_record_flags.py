"""Invoice checks of the invoices read from PDFs (M15-T29): stored with the record, renewed.

A fake reader gives the fields of one invoice (no word boxes), so the field pass stores the record
and its flags in one transaction. Names, numbers and tax codes are invented; the tax codes come
from the testkit (one valid, one failing the checksum).
"""

from __future__ import annotations

import random
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from docsearch.domain.document_fields import DocumentType, FieldLevel, ReadField
from docsearch.fields.base import DocumentReaderRegistry, DocumentText
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.field_answers import FieldAnswerService
from docsearch.services.field_pass import FieldPass
from docsearch.services.invoice_record_checks import RecordChecks
from docsearch_testkit.einvoice_build import tax_code
from docsearch_testkit.invoice_content import failing_tax_code
from tests.unit.index.field_support import amount_read, date_read, text_read
from tests.unit.services._field_seed import add_file, connect_to, open_db

TODAY: Final = date(2026, 12, 25)
NOW: Final = datetime(2026, 12, 25, 9, 0, tzinfo=UTC)
VALID: Final = tax_code(random.Random(11))
FAILING: Final = failing_tax_code(random.Random(11))
TEXT: Final = "Hoa don mau cho kiem tra"


class InvoiceFake:
    """A reader that claims every document and gives the same fields for each of them."""

    needs_words = False

    def __init__(self, fields: tuple[ReadField, ...], doc_type: DocumentType) -> None:
        self.doc_type = doc_type
        self._fields = fields

    def recognise(self, doc: DocumentText) -> bool:
        return True

    def read(self, doc: DocumentText) -> tuple[ReadField, ...]:
        return self._fields


def _invoice_fields(
    *,
    total: Decimal = Decimal("1100"),
    level: FieldLevel = FieldLevel.SURE,
    seller_tax: str | None = VALID,
) -> tuple[ReadField, ...]:
    """An invoice of 1000 + 100 with the given total; the total's level is ``level``."""
    fields: list[ReadField] = [
        date_read("issue_date", date(2026, 3, 1)),
        text_read("currency", "VND"),
        amount_read("subtotal", Decimal("1000")),
        amount_read("vat_total", Decimal("100")),
        amount_read("total", total, level=level),
    ]
    if seller_tax is not None:
        fields.append(text_read("seller_tax_code", seller_tax))
    return tuple(fields)


class Env:
    """An index with a file per content hash; the pass reads them with the fake reader."""

    def __init__(self, tmp_path: Path) -> None:
        self.db = open_db(tmp_path)
        self.conn: IndexConnection = open_migrated_index(self.db)
        self.connect: Callable[[], IndexConnection] = connect_to(self.db)

    def add_invoice(self, name: str, content_hash: str | None = None) -> int:
        return add_file(self.conn, name, [TEXT], content_hash=content_hash)

    def read(
        self, fields: tuple[ReadField, ...], doc_type: DocumentType = DocumentType.INVOICE
    ) -> None:
        registry = DocumentReaderRegistry((InvoiceFake(fields, doc_type),))
        FieldPass(
            self.connect,
            registry,
            clock=lambda: NOW,
            checks=RecordChecks(today=lambda: TODAY),
        ).run()

    def record_id(self, file_id: int) -> int:
        stored = UnitOfWork(self.conn).fields.get_by_file(file_id)
        assert stored is not None
        return stored.id

    def codes(self, file_id: int) -> tuple[str, ...]:
        record_id = self.record_id(file_id)
        return UnitOfWork(self.conn).record_flags.codes_of([record_id]).get(record_id, ())

    def answers(self) -> FieldAnswerService:
        return FieldAnswerService(
            self.connect,
            index_exists=lambda: True,
            now=lambda: NOW,
            checks=RecordChecks(today=lambda: TODAY),
        )

    def close(self) -> None:
        self.conn.close()


@pytest.fixture
def env(tmp_path: Path) -> Env:
    environment = Env(tmp_path)
    yield environment
    environment.close()


def test_a_failed_check_is_stored_with_the_record(env: Env) -> None:
    file_id = env.add_invoice("wrong.pdf")

    env.read(_invoice_fields(total=Decimal("1300")))

    assert env.codes(file_id) == ("total",)


def test_a_consistent_invoice_has_no_flags(env: Env) -> None:
    file_id = env.add_invoice("right.pdf")

    env.read(_invoice_fields())

    assert env.codes(file_id) == ()


def test_a_total_that_is_not_sure_counts_as_missing(env: Env) -> None:
    file_id = env.add_invoice("unsure.pdf")

    env.read(_invoice_fields(total=Decimal("1300"), level=FieldLevel.CHECK))

    assert env.codes(file_id) == ()


def test_a_contract_record_has_no_invoice_flags(env: Env) -> None:
    file_id = env.add_invoice("contract.pdf")

    env.read(_invoice_fields(total=Decimal("1300")), doc_type=DocumentType.CONTRACT)

    assert env.codes(file_id) == ()


def test_a_corrected_total_removes_the_flag_for_every_file_with_that_content(env: Env) -> None:
    first = env.add_invoice("copy_one.pdf", content_hash="same-content")
    second = env.add_invoice("copy_two.pdf", content_hash="same-content")
    env.read(_invoice_fields(total=Decimal("1300")))
    assert env.codes(first) == env.codes(second) == ("total",)

    env.answers().correct(env.record_id(first), ("total", 0), "1100")

    assert env.codes(first) == env.codes(second) == ()


def test_undoing_the_correction_brings_the_flag_back(env: Env) -> None:
    first = env.add_invoice("copy_one.pdf", content_hash="same-content")
    second = env.add_invoice("copy_two.pdf", content_hash="same-content")
    env.read(_invoice_fields(total=Decimal("1300")))
    answers = env.answers()
    answers.correct(env.record_id(first), ("total", 0), "1100")

    answers.undo(env.record_id(second), ("total", 0))

    assert env.codes(first) == env.codes(second) == ("total",)


def test_confirming_an_uncertain_wrong_total_gives_the_flag(env: Env) -> None:
    file_id = env.add_invoice("unsure.pdf")
    env.read(_invoice_fields(total=Decimal("1300"), level=FieldLevel.CHECK))
    assert env.codes(file_id) == ()

    env.answers().confirm(env.record_id(file_id), ("total", 0))

    assert env.codes(file_id) == ("total",)


def test_rejecting_the_total_removes_its_flag(env: Env) -> None:
    file_id = env.add_invoice("rejected.pdf")
    env.read(_invoice_fields(total=Decimal("1300")))

    env.answers().reject(env.record_id(file_id), ("total", 0))

    assert env.codes(file_id) == ()


def test_a_missing_seller_code_gives_no_flag(env: Env) -> None:
    file_id = env.add_invoice("no_seller_code.pdf")

    env.read(_invoice_fields(seller_tax=None))

    assert env.codes(file_id) == ()


def test_a_failing_seller_code_gives_the_tax_code_flag(env: Env) -> None:
    file_id = env.add_invoice("failing_seller_code.pdf")

    env.read(_invoice_fields(seller_tax=FAILING))

    assert env.codes(file_id) == ("tax_code",)
