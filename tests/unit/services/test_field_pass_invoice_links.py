"""The field pass and the PDFs linked to an XML (M15-T27): not read, not waiting, kept."""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.fields.base import RULES_VERSION
from docsearch.index.field_pass_queries import pdf_is_linked, waiting_count
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.services._field_seed import (
    answer_count,
    put_answer,
    read_note,
    record_count,
    record_hash,
)
from tests.unit.services._invoice_pass_support import Setup, _link


@pytest.fixture
def setup(tmp_path: Path) -> Setup:
    env = Setup(tmp_path)
    yield env
    env.close()


def test_a_linked_pdf_is_not_unread_not_waiting_and_gets_no_record(setup: Setup) -> None:
    file_id = setup.add_text_invoice("linked.pdf")
    _link(setup.conn, file_id, "linked.xml")

    counts = setup.run()

    assert counts.read == 0
    assert (record_count(setup.conn), read_note(setup.conn, file_id)) == (0, None)
    assert UnitOfWork(setup.conn).fields.unread(RULES_VERSION, 10) == ()
    assert waiting_count(setup.conn, RULES_VERSION) == 0
    assert pdf_is_linked(setup.conn, file_id)


def test_a_pdf_whose_link_is_removed_is_read(setup: Setup) -> None:
    file_id = setup.add_text_invoice("linked.pdf")
    _link(setup.conn, file_id, "linked.xml")
    setup.run()
    setup.conn.execute("UPDATE invoices SET pdf_file_id = NULL WHERE pdf_file_id = ?", (file_id,))

    assert waiting_count(setup.conn, RULES_VERSION) == 1
    assert setup.run().records == 1
    assert record_hash(setup.conn, file_id) == "hash-linked.pdf"


def test_an_xml_that_arrives_after_the_record_keeps_record_and_answers(setup: Setup) -> None:
    file_id = setup.add_text_invoice("text.pdf")
    setup.run()
    put_answer(setup.conn, "hash-text.pdf", "Hoa don mau")
    before = record_hash(setup.conn, file_id)

    _link(setup.conn, file_id, "arrived-later.xml")
    counts = setup.run()

    assert counts.read == 0
    assert record_hash(setup.conn, file_id) == before
    assert (record_count(setup.conn), answer_count(setup.conn)) == (1, 1)
