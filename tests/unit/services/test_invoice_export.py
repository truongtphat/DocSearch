"""Excel export of the invoice list, read back with openpyxl (M13-T08).

The export is checked against the sidecar truth files of the synthetic set (T02): row counts,
the three sheets, numbers typed as numbers, dates typed as dates, and text guarded against
formulas. Invoices are matched to their rows by the XML file column (the path), because the
broken invoices share their serial and number with a good one.
"""

from __future__ import annotations

import random
from dataclasses import replace
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest
from openpyxl import load_workbook

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.invoice import EInvoice
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.services.export import TargetExistsError
from docsearch.services.indexing import IndexingService
from docsearch.services.invoice_export import FLAG_HEADERS, INVOICE_HEADERS, LINE_HEADERS
from docsearch.services.invoices import InvoiceService
from docsearch_testkit.einvoice_cases import good_cases
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth
from docsearch_testkit.einvoice_xml import build_xml_bytes

PINNED_TODAY = datetime(2025, 3, 15).date()


def _service(db: Path) -> InvoiceService:
    return InvoiceService(
        lambda: open_migrated_index(db), today=lambda: PINNED_TODAY, index_exists=lambda: True
    )


def _sheet(path: Path, title: str) -> list[list[Any]]:
    """Every row of one sheet as a list of openpyxl cells (value and data type)."""
    workbook = load_workbook(path)
    try:
        return [list(row) for row in workbook[title].iter_rows()]
    finally:
        workbook.close()


def _values(rows: list[list[Any]]) -> list[list[object]]:
    return [[cell.value for cell in row] for row in rows]


def _column(rows: list[list[Any]], header: str) -> int:
    return [cell.value for cell in rows[0]].index(header)


@pytest.fixture(scope="module")
def indexed(tmp_path_factory: pytest.TempPathFactory) -> tuple[EInvoiceSet, Path]:
    base = tmp_path_factory.mktemp("invoice_export")
    root = base / "docs"
    db = base / "index.db"
    dataset = generate_einvoices(root, seed=13)
    IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db)).run(
        RunKind.MANUAL
    )
    return dataset, db


@pytest.fixture(scope="module")
def truth(indexed: tuple[EInvoiceSet, Path]) -> dict[str, tuple[EInvoice, tuple[str, ...]]]:
    """Invoice and expected flag codes by the XML path as text (the export's XML file column)."""
    dataset, _db = indexed
    found: dict[str, tuple[EInvoice, tuple[str, ...]]] = {}
    for item in dataset.files:
        if item.group not in ("good", "broken"):
            continue
        path = dataset.root / item.path
        entry = read_truth(path.with_name(f"{path.name}.truth.json"))
        if entry.invoice is None:
            raise AssertionError(f"no invoice in the truth of {item.path}")
        found[str(path)] = (entry.invoice, entry.expected_flags)
    return found


@pytest.fixture(scope="module")
def invoice_rows(
    indexed: tuple[EInvoiceSet, Path], tmp_path_factory: pytest.TempPathFactory
) -> Path:
    target = tmp_path_factory.mktemp("exported") / "all.xlsx"
    assert _service(indexed[1]).export_xlsx(InvoiceQuery(), target) == 22
    return target


def test_export_has_three_sheets_with_headers_and_counts(
    invoice_rows: Path, truth: dict[str, tuple[EInvoice, tuple[str, ...]]]
) -> None:
    assert load_workbook(invoice_rows).sheetnames == ["Invoices", "Lines", "Flags"]
    invoices = _sheet(invoice_rows, "Invoices")
    lines = _sheet(invoice_rows, "Lines")
    flags = _sheet(invoice_rows, "Flags")
    assert _values(invoices[:1]) == [list(INVOICE_HEADERS)]
    assert _values(lines[:1]) == [list(LINE_HEADERS)]
    assert _values(flags[:1]) == [list(FLAG_HEADERS)]
    assert len(invoices) - 1 == len(truth)
    assert len(lines) - 1 == sum(len(inv.lines) for inv, _ in truth.values())
    assert len(flags) - 1 == sum(len(codes) for _, codes in truth.values())


def test_invoice_cells_are_typed_and_equal_the_truth(
    invoice_rows: Path, truth: dict[str, tuple[EInvoice, tuple[str, ...]]]
) -> None:
    rows = _sheet(invoice_rows, "Invoices")
    xml_col = _column(rows, "XML file")
    total_col = _column(rows, "Total")
    date_col = _column(rows, "Issue date")
    number_col = _column(rows, "Number")
    seen: set[str] = set()
    for index, row in enumerate(rows[1:], start=1):
        assert row[0].value == index
        path_text = str(row[xml_col].value)
        seen.add(path_text)
        invoice, _codes = truth[path_text]
        total = row[total_col]
        assert total.data_type == "n", path_text
        assert isinstance(total.value, int | float), path_text
        assert Decimal(str(total.value)) == invoice.total, path_text
        issued = row[date_col].value
        assert isinstance(issued, datetime), path_text
        assert issued.date() == invoice.issue_date, path_text
        assert row[number_col].value == invoice.number, path_text
    assert seen == set(truth)


def test_line_rows_follow_their_invoice_in_order(
    invoice_rows: Path, truth: dict[str, tuple[EInvoice, tuple[str, ...]]]
) -> None:
    invoices = _sheet(invoice_rows, "Invoices")
    xml_col = _column(invoices, "XML file")
    path_of = {row[0].value: str(row[xml_col].value) for row in invoices[1:]}
    lines = _sheet(invoice_rows, "Lines")
    amount_col = _column(lines, "Amount")
    grouped: dict[str, list[tuple[object, Any]]] = {}
    for row in lines[1:]:
        grouped.setdefault(path_of[row[0].value], []).append((row[2].value, row[amount_col]))
    for path_text, (invoice, _codes) in truth.items():
        got = grouped.get(path_text, [])
        assert [name for name, _ in got] == [line.name for line in invoice.lines], path_text
        for (_, cell), line in zip(got, invoice.lines, strict=True):
            if line.amount is not None:
                assert cell.data_type == "n", path_text
                assert Decimal(str(cell.value)) == line.amount, path_text


def test_flag_rows_list_the_failed_checks_of_each_invoice(
    invoice_rows: Path, truth: dict[str, tuple[EInvoice, tuple[str, ...]]]
) -> None:
    invoices = _sheet(invoice_rows, "Invoices")
    xml_col = _column(invoices, "XML file")
    path_of = {row[0].value: str(row[xml_col].value) for row in invoices[1:]}
    flags = _sheet(invoice_rows, "Flags")
    codes: dict[str, list[object]] = {}
    for row in flags[1:]:
        codes.setdefault(path_of[row[0].value], []).append(row[1].value)
    for path_text, (_invoice, expected) in truth.items():
        assert tuple(codes.get(path_text, [])) == expected, path_text


def test_pdf_link_and_joined_flag_codes_match_the_truth(
    invoice_rows: Path, truth: dict[str, tuple[EInvoice, tuple[str, ...]]]
) -> None:
    rows = _sheet(invoice_rows, "Invoices")
    pdf_col = _column(rows, "PDF")
    flags_col = _column(rows, "Flags")
    xml_col = _column(rows, "XML file")
    for row in rows[1:]:
        _invoice, codes = truth[str(row[xml_col].value)]
        assert row[pdf_col].value == "stem"
        assert row[flags_col].value == (", ".join(codes) or None)
    assert sum(1 for row in rows[1:] if row[flags_col].value) == sum(
        1 for _, codes in truth.values() if codes
    )


def test_query_limits_the_rows_written(
    tmp_path: Path,
    indexed: tuple[EInvoiceSet, Path],
    truth: dict[str, tuple[EInvoice, tuple[str, ...]]],
) -> None:
    target = tmp_path / "usd.xlsx"
    usd = sum(1 for inv, _ in truth.values() if inv.currency == "USD")
    assert usd >= 1
    assert _service(indexed[1]).export_xlsx(InvoiceQuery(currency="USD"), target) == usd
    assert len(_sheet(target, "Invoices")) - 1 == usd


def test_existing_target_is_refused_unless_overwrite_is_asked(
    tmp_path: Path, indexed: tuple[EInvoiceSet, Path]
) -> None:
    target = tmp_path / "again.xlsx"
    target.write_bytes(b"not a workbook")
    service = _service(indexed[1])
    with pytest.raises(TargetExistsError):
        service.export_xlsx(InvoiceQuery(), target)
    assert target.read_bytes() == b"not a workbook"
    assert service.export_xlsx(InvoiceQuery(currency="USD"), target, overwrite=True) >= 1
    assert not (tmp_path / "again.xlsx.tmp").exists()


def test_no_index_writes_three_header_only_sheets(tmp_path: Path) -> None:
    def never_connect() -> IndexConnection:
        raise AssertionError("with no index file the export must not connect")

    empty = InvoiceService(never_connect, today=lambda: PINNED_TODAY, index_exists=lambda: False)
    target = tmp_path / "empty.xlsx"
    assert empty.export_xlsx(InvoiceQuery(), target) == 0
    assert load_workbook(target).sheetnames == ["Invoices", "Lines", "Flags"]
    assert _values(_sheet(target, "Invoices")) == [list(INVOICE_HEADERS)]
    assert _values(_sheet(target, "Lines")) == [list(LINE_HEADERS)]
    assert _values(_sheet(target, "Flags")) == [list(FLAG_HEADERS)]


@pytest.fixture(scope="module")
def formula_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One hand-built invoice whose seller name starts with ``=``."""
    base = tmp_path_factory.mktemp("formula_index")
    root = base / "docs"
    root.mkdir()
    case = good_cases(random.Random(13))[0]
    seller = replace(case.invoice.seller, name="=SUM(1)+1")
    invoice = replace(case.invoice, seller=seller)
    (root / "hand.xml").write_bytes(build_xml_bytes(invoice, case.layout))
    db = base / "index.db"
    IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db)).run(
        RunKind.MANUAL
    )
    return db


def test_formula_like_seller_is_written_as_guarded_text(
    tmp_path: Path, formula_index: Path
) -> None:
    target = tmp_path / "formula.xlsx"
    assert _service(formula_index).export_xlsx(InvoiceQuery(), target) == 1
    rows = _sheet(target, "Invoices")
    seller = rows[1][_column(rows, "Seller")]
    assert seller.value == "'=SUM(1)+1"
    assert seller.data_type == "s"
