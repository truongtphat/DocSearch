"""Tests of the replacement gate invoices (M15-T35): each draw shows the required blocks, labels
its values, keeps its table lines clear of its texts, dates the invoice in the year of its serial
and gives the same bytes for the same seed. Messages name no layout.
"""

from __future__ import annotations

from datetime import date

from docsearch.domain.document_fields import DocumentType
from docsearch_testkit.field_truth import INVOICE_NUMBER, INVOICE_SERIAL, ISSUE_DATE, Split
from docsearch_testkit.invoice_content import InvoiceDraft, InvoiceFamily
from docsearch_testkit.invoice_gate import GATE_INVOICES
from docsearch_testkit.invoice_page import pages_pdf
from tests.unit.testkit.invoice_probe import draw_document, printed_problems
from tests.unit.testkit.invoice_real_checks import (
    label_problems,
    line_problems,
    required_problems,
)

DRAWS = 3
REPLACEMENTS: tuple[InvoiceFamily, ...] = tuple(
    family for family in GATE_INVOICES if family.name.startswith("gt_fresh_")
)
NO_TAGS: frozenset[str] = frozenset()


def test_three_replacements_take_the_places_of_the_old_gate_invoices() -> None:
    assert len(REPLACEMENTS) == 3
    assert [family.name for family in GATE_INVOICES] == [
        "gt_strip_parties",
        *(family.name for family in REPLACEMENTS),
        "gt_stock_slip",
    ]
    assert all(family.split is Split.GATE for family in REPLACEMENTS)
    assert all(family.doc_type is DocumentType.INVOICE for family in REPLACEMENTS)


def test_a_replacement_shows_every_required_block() -> None:
    for family in REPLACEMENTS:
        for n in range(DRAWS):
            assert required_problems(draw_document(family, n), NO_TAGS) == []


def test_a_replacement_has_a_field_for_every_printed_passage() -> None:
    for family in REPLACEMENTS:
        for n in range(DRAWS):
            assert printed_problems(draw_document(family, n)) == []


def test_a_replacement_labels_every_value() -> None:
    for family in REPLACEMENTS:
        for n in range(DRAWS):
            assert label_problems(draw_document(family, n)) == []


def test_no_table_line_touches_a_text() -> None:
    for family in REPLACEMENTS:
        for n in range(DRAWS):
            assert line_problems(draw_document(family, n)) == []


def test_the_invoice_date_falls_in_the_year_of_the_serial() -> None:
    for family in REPLACEMENTS:
        for n in range(DRAWS):
            fields = draw_document(family, n).fields()
            serial = next(item.value for item in fields if item.name == INVOICE_SERIAL)
            issued = next(item.value for item in fields if item.name == ISSUE_DATE)
            assert isinstance(serial, str)
            assert isinstance(issued, date)
            assert 2000 + int(serial[1:3]) == issued.year


def test_one_replacement_repeats_the_number_on_page_two() -> None:
    pages = [
        {item.page for item in draw_document(family, n).fields() if item.name == INVOICE_NUMBER}
        for family in REPLACEMENTS
        for n in range(DRAWS)
    ]
    assert any({1, 2} <= found for found in pages)


def test_the_same_seed_gives_the_same_bytes() -> None:
    for family in REPLACEMENTS:
        first = pages_pdf(draw_document(family, 0).pages)
        second = pages_pdf(draw_document(family, 0).pages)
        assert first == second


def test_problem_messages_name_no_layout() -> None:
    for family in REPLACEMENTS:
        empty = InvoiceDraft(family.name, Split.GATE, DocumentType.INVOICE, ())
        messages = " ".join(required_problems(empty, NO_TAGS))
        assert messages
        assert family.name not in messages
