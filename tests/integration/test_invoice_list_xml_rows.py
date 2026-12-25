"""``--source xml`` equals ``InvoiceService`` on an index that also holds PDF records (M15-T14).

The index holds the whole synthetic e-invoice set and invented PDF records: one of its own, one
with an amount to check, and one with the serial, number, code and total of an XML invoice. The
filter values come from the truth sidecars.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from docsearch.domain.document_fields import FieldLevel
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import InvoiceListQuery, InvoiceSource
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.invoices import InvoiceService
from tests.support.invoice_index import Truth, index_dataset, load_truth, migrated_connector
from tests.unit.index.invoice_list_support import TAX_C, invoice_record, pdf_invoice

TODAY = date(2026, 6, 1)
XML_INVOICES = 22
XML_ONLY = frozenset({InvoiceSource.XML})
Services = tuple[InvoiceService, InvoiceListService]


@pytest.fixture(scope="module")
def index(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, tuple[Truth, ...]]:
    work = tmp_path_factory.mktemp("xml_rows")
    connect = migrated_connector(work / "index.db")
    truth = load_truth(index_dataset(work / "docs", connect), connect)
    first = truth[0].invoice
    conn = connect()
    try:
        pdf_invoice(conn, "own.pdf", invoice_record(seller_tax=TAX_C, total=Decimal(70)))
        pdf_invoice(
            conn,
            "check.pdf",
            invoice_record(
                number="8", seller_tax=TAX_C, total=Decimal(80), levels={"total": FieldLevel.CHECK}
            ),
        )
        pdf_invoice(
            conn,
            "same.pdf",
            invoice_record(
                serial=first.serial,
                number=first.number,
                seller_tax=first.seller.tax_code,
                total=first.total,
                day=first.issue_date,
            ),
        )
    finally:
        conn.close()
    return work / "index.db", truth


@pytest.fixture(scope="module")
def services(index: tuple[Path, tuple[Truth, ...]]) -> Services:
    db, _truth = index
    connect = migrated_connector(db)
    return (
        InvoiceService(connect, today=lambda: TODAY, index_exists=db.exists),
        InvoiceListService(connect, today=lambda: TODAY, index_exists=db.exists),
    )


def _filters(truth: tuple[Truth, ...]) -> dict[str, dict[str, Any]]:
    """Every filter of the list, each with values that match some of the invoices."""
    invoices = [item.invoice for item in truth]
    totals = sorted(item.total for item in invoices)
    days = sorted(item.issue_date for item in invoices)
    middle = len(invoices) // 2
    return {
        "none": {},
        "seller": {"seller": invoices[0].seller.name.split()[-1]},
        "buyer": {"buyer": invoices[0].buyer.name.split()[-1]},
        "tax_code": {"tax_code": invoices[0].seller.tax_code},
        "date_from": {"date_from": days[middle]},
        "date_to": {"date_to": days[middle]},
        "total_min": {"total_min": totals[middle]},
        "total_max": {"total_max": totals[middle]},
        "currency": {"currency": invoices[0].currency},
        "flagged": {"flagged_only": True},
    }


def test_the_pdf_records_are_in_the_index(services: Services) -> None:
    _xml, lists = services
    page = lists.list(InvoiceListQuery(base=InvoiceQuery(limit=100)))

    assert page.total == XML_INVOICES + 2, "two PDFs are listed, the third is hidden by its XML"


@pytest.mark.parametrize("sort", list(InvoiceSort), ids=[sort.value for sort in InvoiceSort])
def test_the_xml_rows_equal_the_invoice_service(
    services: Services, index: tuple[Path, tuple[Truth, ...]], sort: InvoiceSort
) -> None:
    xml, lists = services
    for name, options in _filters(index[1]).items():
        query = InvoiceQuery(sort=sort, limit=100, **options)
        combined = InvoiceListQuery(base=query, sources=XML_ONLY)
        expected, found = xml.list(query), lists.list(combined)
        assert expected.total > 0, f"the filter {name} matches nothing"
        if name == "none":
            assert expected.total == XML_INVOICES
        assert [row.id for row in found.items] == [item.id for item in expected.items], name
        assert found.total == expected.total, name
        report = lists.totals(combined)
        assert [
            (line.currency, line.count, line.subtotal, line.vat_total, line.total)
            for line in report.lines
        ] == [
            (line.currency, line.count, line.subtotal, line.vat_total, line.total)
            for line in xml.totals(query)
        ], name
        assert all(line.to_check == 0 and line.copies == 0 for line in report.lines), name
        assert report.without_currency == 0, name
