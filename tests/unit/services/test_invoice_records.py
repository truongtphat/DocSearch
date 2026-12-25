"""Records of the invoice list in the service (M15-T14): detail, path, cover, paths, sums, export.

Every invoice here is invented, as in ``test_invoice_list.py``; the helpers come from the
invoice-list test support. Each test builds its own index in ``tmp_path``.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest
from openpyxl import load_workbook

from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldLevel,
    FieldState,
    RecordSource,
)
from docsearch.domain.document_lists import SELLER_TAX_CODE
from docsearch.domain.invoice import InvoiceSort
from docsearch.domain.invoice_list import InvoiceListQuery, InvoiceSource
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.index.migrate import open_migrated_index
from docsearch.services.invoice_export import FIELD_HEADERS, INVOICE_HEADERS
from docsearch.services.invoice_list import InvoiceListService
from tests.unit.index.field_support import store
from tests.unit.index.invoice_list_support import (
    TAX_A,
    TAX_C,
    answer_invoice,
    invoice_record,
    pdf_file,
    pdf_invoice,
    xml_invoice,
)

TODAY: Final = date(2026, 6, 1)
DAY: Final = date(2026, 1, 2)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


def _service(db: Path, opened: list[int] | None = None) -> InvoiceListService:
    def connect() -> sqlite3.Connection:
        if opened is not None:
            opened.append(1)
        return open_migrated_index(db)

    return InvoiceListService(connect, today=lambda: TODAY, index_exists=db.exists)


def _with(db: Path, step: Callable[[sqlite3.Connection], object]) -> None:
    conn = open_migrated_index(db)
    try:
        step(conn)
    finally:
        conn.close()


def _pdf_id(db: Path, name: str) -> int:
    """The record id of the PDF named ``name`` (the record of its file)."""
    conn = open_migrated_index(db)
    try:
        row = conn.execute(
            "SELECT r.id FROM document_records r JOIN files f ON f.id = r.file_id "
            "WHERE f.path LIKE ?",
            (f"%{name}",),
        ).fetchone()
    finally:
        conn.close()
    return int(row[0])


def _totals(db: Path) -> dict[str, tuple[int, Decimal, int, int]]:
    report = _service(db).totals(InvoiceListQuery(base=InvoiceQuery()))
    return {
        line.currency: (line.count, line.total, line.to_check, line.copies) for line in report.lines
    }


def test_a_record_shows_its_row_path_fields_and_copies(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_invoice(conn, "a.pdf", invoice_record(total=Decimal(100)))
        pdf_invoice(conn, "b.pdf", invoice_record(total=Decimal(100)))

    _with(db_path, build)
    record_id = _pdf_id(db_path, "a.pdf")

    detail = _service(db_path).show_record(record_id)

    assert detail is not None
    assert detail.row.source is InvoiceSource.PDF
    assert detail.row.total == Decimal(100)
    assert detail.row.copies == 1
    assert [copy.path.name for copy in detail.copies] == ["b.pdf"]
    assert detail.path.name == "a.pdf"
    assert detail.covered_by is None
    assert {field.read.name for field in detail.stored.record.fields} >= {"total", "invoice_number"}


def test_a_missing_record_has_no_record_detail(db_path: Path) -> None:
    assert _service(db_path).show_record(999) is None
    assert _service(db_path).show_record_by_path(Path("Synthetic/none.pdf")) is None


def test_a_contract_record_has_no_invoice_detail(db_path: Path) -> None:
    holder: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        file_id = pdf_file(conn, "contract.pdf", "hash-contract")
        contract = DocumentRecord(DocumentType.CONTRACT, RecordSource.TEXT, 1, ())
        holder["id"] = store(conn, file_id, "hash-contract", contract)

    _with(db_path, build)

    assert _service(db_path).show_record(holder["id"]) is None
    assert _service(db_path).show_record_by_path(Path("Synthetic/contract.pdf")) is None


def test_a_record_is_found_by_its_path_in_another_case(db_path: Path) -> None:
    _with(db_path, lambda conn: pdf_invoice(conn, "a.pdf", invoice_record()))
    record_id = _pdf_id(db_path, "a.pdf")

    exact = _service(db_path).show_record_by_path(Path("Synthetic") / "a.pdf")
    other_case = _service(db_path).show_record_by_path(Path("SYNTHETIC") / "A.PDF")

    assert exact is not None and exact.id == record_id
    assert other_case is not None and other_case.id == record_id


def test_a_pdf_hidden_behind_its_xml_names_that_invoice(db_path: Path) -> None:
    holder: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        holder["xml"] = xml_invoice(conn, "a.xml")
        pdf_invoice(conn, "a.pdf", invoice_record())

    _with(db_path, build)
    detail = _service(db_path).show_record(_pdf_id(db_path, "a.pdf"))

    assert detail is not None
    assert detail.covered_by == holder["xml"]
    page = _service(db_path).list(InvoiceListQuery(base=InvoiceQuery(limit=10)))
    assert [row.source for row in page.items] == [InvoiceSource.XML]


def test_the_page_carries_the_paths_of_its_files_in_one_read(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "x.xml", seller_tax=TAX_A)
        pdf_invoice(conn, "p.pdf", invoice_record(seller_tax=TAX_C, total=Decimal(200)))

    _with(db_path, build)
    page = _service(db_path).list(InvoiceListQuery(base=InvoiceQuery(limit=10)))

    names = sorted(path.name for path in page.file_paths.values())
    assert names == ["p.pdf", "x.xml"]
    for row in page.items:
        assert row.file_id in page.file_paths


@pytest.mark.parametrize("rows", [5, 50])
def test_one_list_call_opens_one_connection_whatever_the_row_count(
    db_path: Path, rows: int
) -> None:
    def build(conn: sqlite3.Connection) -> None:
        for index in range(rows):
            pdf_invoice(conn, f"p{index}.pdf", invoice_record(number=str(index + 1)))

    _with(db_path, build)
    opened: list[int] = []
    page = _service(db_path, opened).list(InvoiceListQuery(base=InvoiceQuery(limit=100)))

    assert len(page.items) == rows
    assert len(opened) == 1


def test_an_amount_to_check_is_not_summed_and_is_counted_beside_it(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "x.xml", total="100", seller_tax=TAX_A)
        pdf_invoice(
            conn,
            "p.pdf",
            invoice_record(
                seller_tax=TAX_C,
                total=Decimal(70),
                levels={"total": FieldLevel.CHECK},
            ),
        )

    _with(db_path, build)

    assert _totals(db_path) == {"VND": (1, Decimal(100), 1, 0)}


def test_confirming_the_last_open_amount_moves_it_into_the_total(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_invoice(
            conn,
            "p.pdf",
            invoice_record(total=Decimal(70), levels={"total": FieldLevel.CHECK}),
        )

    _with(db_path, build)
    assert _totals(db_path) == {"VND": (0, Decimal(0), 1, 0)}

    _with(
        db_path,
        lambda conn: answer_invoice(conn, "hash-p.pdf", "total", Decimal(70), FieldState.CONFIRMED),
    )
    assert _totals(db_path) == {"VND": (1, Decimal(70), 0, 0)}


def test_an_amount_without_a_currency_is_in_no_line_but_counted(db_path: Path) -> None:
    _with(
        db_path,
        lambda conn: pdf_invoice(conn, "p.pdf", invoice_record(currency=None, total=Decimal(5))),
    )

    report = _service(db_path).totals(InvoiceListQuery(base=InvoiceQuery()))

    assert report.lines == ()
    assert report.without_currency == 1


def test_the_list_sources_and_needs_checking_filter_the_rows(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "x.xml", seller_tax=TAX_A)
        pdf_invoice(
            conn,
            "p.pdf",
            invoice_record(seller_tax=TAX_C, total=Decimal(70), levels={"total": FieldLevel.CHECK}),
        )

    _with(db_path, build)
    service = _service(db_path)

    def sources(query: InvoiceListQuery) -> list[InvoiceSource]:
        return [row.source for row in service.list(query).items]

    base = InvoiceQuery(limit=10, sort=InvoiceSort.DATE_ASC)
    assert sources(InvoiceListQuery(base=base, sources=frozenset({InvoiceSource.XML}))) == [
        InvoiceSource.XML
    ]
    assert sources(InvoiceListQuery(base=base, sources=frozenset({InvoiceSource.PDF}))) == [
        InvoiceSource.PDF
    ]
    assert sources(InvoiceListQuery(base=base, needs_checking=True)) == [InvoiceSource.PDF]


def test_the_export_writes_amounts_as_numbers_and_a_formula_like_seller_as_text(
    db_path: Path, tmp_path: Path
) -> None:
    _with(
        db_path,
        lambda conn: pdf_invoice(
            conn, "p.pdf", invoice_record(seller="=SUM(A1)", total=Decimal(70))
        ),
    )
    target = tmp_path / "typed.xlsx"

    _service(db_path).export_xlsx(InvoiceListQuery(base=InvoiceQuery(limit=10)), target)

    book = load_workbook(target)
    try:
        sheet = book["Invoices"]
        headers = [cell.value for cell in sheet[1]]
        seller = sheet.cell(row=2, column=headers.index("Seller") + 1)
        total = sheet.cell(row=2, column=headers.index("Total") + 1)
    finally:
        book.close()
    assert seller.data_type != "f", "a text that starts with = must not become a formula"
    assert total.data_type == "n"
    assert total.value == 70


def test_the_export_has_the_new_columns_and_one_row_per_listed_row(
    db_path: Path, tmp_path: Path
) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "x.xml", seller_tax=TAX_A)
        pdf_invoice(
            conn,
            "p.pdf",
            invoice_record(seller_tax=TAX_C, total=Decimal(70), levels={"total": FieldLevel.CHECK}),
        )

    _with(db_path, build)
    target = tmp_path / "out.xlsx"
    query = InvoiceListQuery(base=InvoiceQuery(limit=10))

    written = _service(db_path).export_xlsx(query, target)

    listed = _service(db_path).list(query).total
    assert written == listed == 2
    book = load_workbook(target, read_only=True)
    try:
        rows = [list(row) for row in book["Invoices"].iter_rows(values_only=True)]
        fields = [list(row) for row in book["Fields"].iter_rows(values_only=True)]
    finally:
        book.close()
    assert rows[0] == list(INVOICE_HEADERS)
    assert rows[0][-5:] == ["Source", "Settled", "To check", "Copies", "File"]
    sources = {row[18]: row for row in rows[1:]}
    assert sources["xml"][19] == "yes"
    assert sources["pdf"][19] == "no"
    pdf_column = INVOICE_HEADERS.index("PDF")
    xml_column = INVOICE_HEADERS.index("XML file")
    assert sources["pdf"][pdf_column] is None
    assert sources["pdf"][xml_column] is None
    assert str(sources["pdf"][-1]).endswith("p.pdf")
    assert str(sources["xml"][-1]).endswith("x.xml")
    assert fields[0] == list(FIELD_HEADERS)
    assert len(fields) > 1


def test_a_linked_pdf_without_a_record_has_its_xml_cover(db_path: Path) -> None:
    holder: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        holder["pdf"] = pdf_file(conn, "l.pdf", "hash-l")
        holder["xml"] = xml_invoice(conn, "x.xml", pdf_file_id=holder["pdf"])

    _with(db_path, build)

    assert _service(db_path).cover_of_path(Path("Synthetic/l.pdf")) == holder["xml"]
    assert _service(db_path).cover_of_path(Path("SYNTHETIC/L.PDF")) == holder["xml"]
    assert _service(db_path).show_record_by_path(Path("Synthetic/l.pdf")) is None


def test_a_copy_in_another_folder_with_the_same_content_has_the_cover(db_path: Path) -> None:
    holder: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        linked = pdf_file(conn, "l.pdf", "hash-same")
        holder["xml"] = xml_invoice(conn, "x.xml", pdf_file_id=linked)
        pdf_file(conn, "other/copy.pdf", "hash-same")

    _with(db_path, build)

    assert _service(db_path).cover_of_path(Path("Synthetic/other/copy.pdf")) == holder["xml"]


def test_a_file_with_no_link_and_other_content_has_no_cover(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_file(conn, "free.pdf", "hash-free")
        xml_invoice(conn, "x.xml")

    _with(db_path, build)

    assert _service(db_path).cover_of_path(Path("Synthetic/free.pdf")) is None
    assert _service(db_path).cover_of_path(Path("Synthetic/none.pdf")) is None


def _linked(conn: sqlite3.Connection, hit: bool) -> None:
    """Rule (a): the XML invoice is linked to the PDF's file (near miss: not linked)."""
    file_id, _ = pdf_invoice(
        conn, "p.pdf", invoice_record(serial="ZZ", number="99", seller_tax=TAX_C)
    )
    xml_invoice(conn, "x.xml", pdf_file_id=file_id if hit else None)


def _same_keys(conn: sqlite3.Connection, hit: bool) -> None:
    """Rule (b): same serial, number and settled seller tax code (near miss: another code)."""
    pdf_invoice(
        conn, "p.pdf", invoice_record(seller_tax=TAX_A if hit else TAX_C, total=Decimal(100))
    )
    xml_invoice(conn, "x.xml", total="100")


def _missing_code(conn: sqlite3.Connection, hit: bool) -> None:
    """Rule (b): no seller tax code on the PDF, same total and date (near miss: other total)."""
    pdf_invoice(conn, "p.pdf", invoice_record(seller_tax=None, total=Decimal(100)))
    xml_invoice(conn, "x.xml", total="100" if hit else "101")


def _unsettled_code(conn: sqlite3.Connection, hit: bool) -> None:
    """Rule (b): the PDF's seller tax code is unsettled, same total and date (near: other total)."""
    pdf_invoice(
        conn,
        "p.pdf",
        invoice_record(
            seller_tax=TAX_C, total=Decimal(100), levels={SELLER_TAX_CODE: FieldLevel.CHECK}
        ),
    )
    xml_invoice(conn, "x.xml", total="100" if hit else "101")


def _same_content(conn: sqlite3.Connection, hit: bool) -> None:
    """Rule (c): the PDF has the content of a file linked to an XML (near: other content)."""
    linked, _ = pdf_invoice(
        conn, "l.pdf", invoice_record(serial="ZZ", number="98", seller_tax=TAX_C), content_hash="H"
    )
    xml_invoice(conn, "x.xml", pdf_file_id=linked)
    pdf_invoice(
        conn,
        "p.pdf",
        invoice_record(serial="YY", number="97", seller_tax=TAX_C),
        content_hash="H" if hit else "G",
    )


@pytest.mark.parametrize(
    "builder", [_linked, _same_keys, _missing_code, _unsettled_code, _same_content]
)
@pytest.mark.parametrize("hit", [True, False], ids=["covered", "near-miss"])
def test_covered_by_is_set_exactly_when_the_list_hides_the_record(
    db_path: Path, builder: Callable[[sqlite3.Connection, bool], None], hit: bool
) -> None:
    _with(db_path, lambda conn: builder(conn, hit))
    record_id = _pdf_id(db_path, "p.pdf")
    query = InvoiceListQuery(base=InvoiceQuery(limit=50))
    listed = {
        row.id for row in _service(db_path).list(query).items if row.source is not InvoiceSource.XML
    }

    detail = _service(db_path).show_record(record_id)

    assert detail is not None
    hidden = record_id not in listed
    assert hidden == hit
    assert (detail.covered_by is not None) == hidden
