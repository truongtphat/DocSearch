"""Refs of the invoice list (M15-T14): ``12`` is an XML invoice, ``r12`` a PDF or scan record.

A ref is parsed without a database; a text that is no ref, a record with no digits, and an id the
index cannot hold are all None, so the command reports them as usage errors.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from docsearch.domain.invoice_list import InvoiceListQuery, InvoiceRow, InvoiceSource
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.invoice_record import MAX_REF_ID, InvoiceRef, RefKind, parse_ref, ref_of


def _row(source: InvoiceSource, row_id: int) -> InvoiceRow:
    return InvoiceRow(
        source=source,
        id=row_id,
        file_id=1,
        form=None,
        serial=None,
        number=None,
        issue_date=date(2026, 1, 2),
        seller_name=None,
        seller_tax_code=None,
        buyer_name=None,
        buyer_tax_code=None,
        currency="VND",
        subtotal=None,
        vat_total=None,
        total=Decimal(100),
        settled=True,
    )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("12", InvoiceRef(RefKind.XML, 12)),
        ("0012", InvoiceRef(RefKind.XML, 12)),
        ("r12", InvoiceRef(RefKind.RECORD, 12)),
        ("R7", InvoiceRef(RefKind.RECORD, 7)),
        ("r0", InvoiceRef(RefKind.RECORD, 0)),
        (str(MAX_REF_ID), InvoiceRef(RefKind.XML, MAX_REF_ID)),
        ("r" + "0" * 30 + "7", InvoiceRef(RefKind.RECORD, 7)),
    ],
)
def test_a_ref_parses_to_its_id_range_and_id(text: str, expected: InvoiceRef) -> None:
    assert parse_ref(text) == expected


@pytest.mark.parametrize(
    "text",
    ["r", "R", "rr1", "1a", "", " 12", "12.5", "-1", str(MAX_REF_ID + 1), "9" * 5000, "r9" * 9],
)
def test_text_that_is_no_ref_or_no_row_can_have_it_is_none(text: str) -> None:
    assert parse_ref(text) is None


def test_ref_of_names_xml_by_bare_id_and_records_with_r() -> None:
    assert ref_of(_row(InvoiceSource.XML, 12)) == "12"
    assert ref_of(_row(InvoiceSource.PDF, 12)) == "r12"
    assert ref_of(_row(InvoiceSource.SCAN, 3)) == "r3"


def test_the_ref_of_a_row_parses_back_to_the_same_row() -> None:
    for source, row_id in ((InvoiceSource.XML, 40), (InvoiceSource.PDF, 41)):
        parsed = parse_ref(ref_of(_row(source, row_id)))
        assert parsed is not None
        assert parsed.id == row_id
        assert (parsed.kind is RefKind.XML) == (source is InvoiceSource.XML)


def test_a_list_query_needs_at_least_one_source() -> None:
    with pytest.raises(ValueError, match="sources must not be empty"):
        InvoiceListQuery(base=InvoiceQuery(), sources=frozenset())
