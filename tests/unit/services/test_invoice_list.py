"""The combined invoice list (M15-T28): XML invoices and PDF invoices, never counted twice.

Every invoice here is invented. The tax codes fail the official checksum. Each test builds its own
index in ``tmp_path``; the helpers open a fresh connection for each step, as the app does.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Final

import pytest

from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_fields import FieldLevel, FieldState, RecordSource
from docsearch.domain.invoice import InvoiceFlag, InvoiceSort
from docsearch.domain.invoice_list import (
    InvoiceListPage,
    InvoiceListQuery,
    InvoiceListTotalsReport,
    InvoiceSource,
)
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.invoices import InvoiceService
from tests.unit.index.field_support import full_contract, store
from tests.unit.index.invoice_list_support import (
    TAX_A,
    TAX_C,
    answer_invoice,
    invoice_record,
    pdf_file,
    pdf_invoice,
    undo_invoice,
    xml_invoice,
)

TODAY: Final = date(2026, 6, 1)
DAY: Final = date(2026, 1, 2)
Key = tuple[InvoiceSource, int]
Step = Callable[[sqlite3.Connection], object]


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    """The path of a migrated, empty index."""
    path = tmp_path / "index.db"
    open_migrated_index(path).close()
    return path


def _service(db: Path) -> InvoiceListService:
    return InvoiceListService(
        lambda: open_migrated_index(db), today=lambda: TODAY, index_exists=db.exists
    )


def _with(db: Path, step: Step) -> None:
    """Run one step on a fresh connection, then close it."""
    conn = open_migrated_index(db)
    try:
        step(conn)
    finally:
        conn.close()


def _listed(db: Path, base: InvoiceQuery | None = None) -> list[Key]:
    page = _service(db).list(InvoiceListQuery(base=base or InvoiceQuery(limit=1000)))
    return [(row.source, row.id) for row in page.items]


def _sources(db: Path, base: InvoiceQuery | None = None) -> list[InvoiceSource]:
    return [source for source, _ in _listed(db, base)]


def _totals(db: Path) -> dict[str, tuple[int, Decimal, int, int]]:
    report = _service(db).totals(InvoiceListQuery(base=InvoiceQuery()))
    return {
        line.currency: (line.count, line.total, line.to_check, line.copies) for line in report.lines
    }


def _xml_file_id(db: Path, invoice_id: int) -> int:
    conn = open_migrated_index(db)
    try:
        row = conn.execute("SELECT file_id FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
    finally:
        conn.close()
    return int(row[0])


@pytest.mark.parametrize("xml_first", [True, False])
def test_one_invoice_in_both_forms_is_one_row_and_one_sum(db_path: Path, xml_first: bool) -> None:
    def build(conn: sqlite3.Connection) -> None:
        if xml_first:
            xml_invoice(conn, "a.xml")
            pdf_invoice(conn, "a.pdf", invoice_record())
        else:
            pdf_invoice(conn, "a.pdf", invoice_record())
            xml_invoice(conn, "a.xml")

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}

    def pass_again(conn: sqlite3.Connection) -> None:
        with UnitOfWork(conn) as uow:
            stored = uow.fields.get_by_file(_file_id_of(conn, "a.pdf"))
        assert stored is not None
        store(conn, stored.file_id, stored.content_hash, stored.record)

    _with(db_path, pass_again)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}


def _file_id_of(conn: sqlite3.Connection, name: str) -> int:
    row = conn.execute("SELECT id FROM files WHERE path LIKE ?", (f"%{name}",)).fetchone()
    return int(row[0])


def test_removing_the_xml_lists_the_pdf_again_with_its_answers(db_path: Path) -> None:
    holder: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        holder["xml"] = xml_invoice(conn, "a.xml")
        pdf_invoice(conn, "a.pdf", invoice_record(levels={"invoice_number": FieldLevel.CHECK}))
        answer_invoice(conn, "hash-a.pdf", "invoice_number", "32", FieldState.CONFIRMED)

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]

    file_id = _xml_file_id(db_path, holder["xml"])
    _with(db_path, lambda conn: conn.execute("DELETE FROM files WHERE id = ?", (file_id,)))
    assert _sources(db_path) == [InvoiceSource.PDF]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}


def test_number_and_serial_match_as_keys(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml", serial="C24TAA", number="00000032")
        pdf_invoice(conn, "a.pdf", invoice_record(serial="c24 taa", number="32"))

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}


def test_two_sellers_with_one_serial_and_number_are_two_invoices(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml", seller_tax=TAX_A, total="100")
        pdf_invoice(conn, "b.pdf", invoice_record(seller_tax=TAX_C, total=Decimal(200)))

    _with(db_path, build)
    assert len(_listed(db_path)) == 2
    assert _totals(db_path) == {"VND": (2, Decimal(300), 0, 0)}


def test_misread_seller_code_with_same_total_and_date_is_hidden(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml", seller_tax=TAX_A, total="100", day=DAY)
        record = invoice_record(
            seller_tax=TAX_C,
            total=Decimal(100),
            day=DAY,
            levels={"seller_tax_code": FieldLevel.CHECK},
        )
        pdf_invoice(conn, "a.pdf", record)

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}


def test_xml_without_a_seller_code_hides_the_pdf_with_same_total_and_date(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml", seller_tax=None, total="100", day=DAY)
        pdf_invoice(conn, "a.pdf", invoice_record(total=Decimal(100), day=DAY))

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}


def test_misread_seller_code_with_another_total_is_listed_not_summed(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml", seller_tax=TAX_A, total="100", day=DAY)
        record = invoice_record(
            seller_tax=TAX_C,
            total=Decimal(150),
            day=DAY,
            levels={"seller_tax_code": FieldLevel.CHECK},
        )
        pdf_invoice(conn, "a.pdf", record)

    _with(db_path, build)
    assert len(_listed(db_path)) == 2
    assert _totals(db_path) == {"VND": (1, Decimal(100), 1, 0)}


def test_serial_to_check_is_listed_not_summed_until_confirmed_and_again_after_undo(
    db_path: Path,
) -> None:
    _with(
        db_path,
        lambda conn: pdf_invoice(
            conn, "a.pdf", invoice_record(levels={"invoice_serial": FieldLevel.CHECK})
        ),
    )
    assert len(_listed(db_path)) == 1
    assert _totals(db_path) == {"VND": (0, Decimal(0), 1, 0)}

    _with(
        db_path,
        lambda conn: answer_invoice(
            conn, "hash-a.pdf", "invoice_serial", "C24TAA", FieldState.CONFIRMED
        ),
    )
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}

    _with(db_path, lambda conn: undo_invoice(conn, "hash-a.pdf", "invoice_serial"))
    assert _totals(db_path) == {"VND": (0, Decimal(0), 1, 0)}


def test_number_missing_is_listed_and_to_check(db_path: Path) -> None:
    _with(db_path, lambda conn: pdf_invoice(conn, "a.pdf", invoice_record(number=None)))
    assert len(_listed(db_path)) == 1
    assert _totals(db_path) == {"VND": (0, Decimal(0), 1, 0)}


def test_corrected_serial_changes_what_is_hidden_in_both_directions(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml", serial="C24TAA")
        pdf_invoice(conn, "a.pdf", invoice_record(serial="C24TAB"))

    _with(db_path, build)
    assert len(_listed(db_path)) == 2
    _with(
        db_path,
        lambda conn: answer_invoice(
            conn, "hash-a.pdf", "invoice_serial", "C24TAB", FieldState.CORRECTED, value="C24TAA"
        ),
    )
    assert len(_listed(db_path)) == 1
    _with(
        db_path,
        lambda conn: answer_invoice(
            conn, "hash-a.pdf", "invoice_serial", "C24TAB", FieldState.CORRECTED, value="C24TAZ"
        ),
    )
    assert len(_listed(db_path)) == 2


def test_two_settled_copies_with_different_totals_are_one_to_check(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_invoice(conn, "a.pdf", invoice_record(total=Decimal(100)))
        pdf_invoice(conn, "b.pdf", invoice_record(total=Decimal(200)))

    _with(db_path, build)
    assert len(_listed(db_path)) == 2
    assert _totals(db_path) == {"VND": (0, Decimal(0), 1, 1)}


def test_text_pdf_and_scan_of_one_invoice_are_two_rows_and_one_sum(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_invoice(conn, "a.pdf", invoice_record())
        pdf_invoice(conn, "scan.pdf", invoice_record(source=RecordSource.SCAN))

    _with(db_path, build)
    page = _service(db_path).list(InvoiceListQuery(base=InvoiceQuery()))
    assert sorted(row.source for row in page.items) == [InvoiceSource.PDF, InvoiceSource.SCAN]
    assert [row.copies for row in page.items] == [1, 1]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 1)}


def test_same_content_in_two_folders_counts_once(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_invoice(conn, "folder1.pdf", invoice_record(), content_hash="same")
        pdf_invoice(conn, "folder2.pdf", invoice_record(), content_hash="same")

    _with(db_path, build)
    assert len(_listed(db_path)) == 2
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 1)}


def test_record_with_total_and_no_currency_is_in_no_line(db_path: Path) -> None:
    _with(db_path, lambda conn: pdf_invoice(conn, "a.pdf", invoice_record(currency=None)))
    report: InvoiceListTotalsReport = _service(db_path).totals(
        InvoiceListQuery(base=InvoiceQuery())
    )
    assert report.lines == ()
    assert report.without_currency == 1
    assert len(_listed(db_path)) == 1


def _flag_xml(conn: sqlite3.Connection, invoice_id: int) -> None:
    """Give an XML invoice one failed check (its flag row and its count)."""
    conn.execute(
        "INSERT INTO invoice_flags (invoice_id, position, code, message_key, values_json) "
        "VALUES (?, 0, 'total', 'invoice.flag.total', '[]')",
        (invoice_id,),
    )
    conn.execute("UPDATE invoices SET flag_count = 1 WHERE id = ?", (invoice_id,))


def _flag_record(conn: sqlite3.Connection, record_id: int) -> None:
    """Give a PDF or scan record one failed check (M15-T29)."""
    with UnitOfWork(conn) as uow:
        uow.record_flags.replace(record_id, (InvoiceFlag("total", "invoice.flag.total"),))


def test_flagged_only_lists_the_flagged_xml_pdf_and_scan_rows(db_path: Path) -> None:
    ids: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        ids["xml"] = xml_invoice(conn, "a.xml", number="1")
        _flag_xml(conn, ids["xml"])
        xml_invoice(conn, "b.xml", number="2")
        ids["pdf"] = pdf_invoice(conn, "c.pdf", invoice_record(number="3"))[1]
        _flag_record(conn, ids["pdf"])
        pdf_invoice(conn, "d.pdf", invoice_record(number="4"))
        scan = invoice_record(number="5", source=RecordSource.SCAN)
        ids["scan"] = pdf_invoice(conn, "e.pdf", scan)[1]
        _flag_record(conn, ids["scan"])
        # Hidden: the XML "2" has the same serial, number, total and date (D-119 b).
        hidden = invoice_record(number="2", seller_tax=None)
        _flag_record(conn, pdf_invoice(conn, "f.pdf", hidden)[1])

    _with(db_path, build)
    listed = _listed(db_path, InvoiceQuery(flagged_only=True, limit=1000))
    assert sorted(listed) == sorted(
        [
            (InvoiceSource.XML, ids["xml"]),
            (InvoiceSource.PDF, ids["pdf"]),
            (InvoiceSource.SCAN, ids["scan"]),
        ]
    )
    page = _service(db_path).list(InvoiceListQuery(base=InvoiceQuery(flagged_only=True)))
    assert page.total == len(listed)
    assert {row.source: row.flag_codes for row in page.items} == {
        InvoiceSource.XML: ("total",),
        InvoiceSource.PDF: ("total",),
        InvoiceSource.SCAN: ("total",),
    }


def test_flagged_only_pages_and_sorts_like_the_full_flagged_list(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        for number, total in (("11", "300"), ("12", "100"), ("13", "200")):
            record = invoice_record(number=number, total=Decimal(total))
            _flag_record(conn, pdf_invoice(conn, f"p{number}.pdf", record)[1])
        _flag_xml(conn, xml_invoice(conn, "x.xml", number="14", total="250"))
        xml_invoice(conn, "clean.xml", number="15", total="999")

    _with(db_path, build)
    query = InvoiceQuery(flagged_only=True, sort=InvoiceSort.TOTAL_DESC)
    everything = _listed(
        db_path, InvoiceQuery(flagged_only=True, sort=InvoiceSort.TOTAL_DESC, limit=1000)
    )
    pages: list[Key] = []
    for offset in (0, 2):
        page = _service(db_path).list(InvoiceListQuery(base=replace(query, limit=2, offset=offset)))
        assert page.total == len(everything) == 4
        pages.extend((row.source, row.id) for row in page.items)
    assert pages == everything


def test_needs_checking_leaves_xml_rows_out(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml")
        record = invoice_record(number="99", levels={"invoice_number": FieldLevel.CHECK})
        pdf_invoice(conn, "b.pdf", record)

    _with(db_path, build)
    page = _service(db_path).list(InvoiceListQuery(base=InvoiceQuery(), needs_checking=True))
    assert [row.source for row in page.items] == [InvoiceSource.PDF]


def test_empty_sources_are_refused() -> None:
    with pytest.raises(ValueError, match="sources must not be empty"):
        InvoiceListQuery(base=InvoiceQuery(), sources=frozenset())


def test_no_index_gives_an_empty_page_and_empty_totals(tmp_path: Path) -> None:
    missing = tmp_path / "none.db"
    service = InvoiceListService(
        lambda: open_migrated_index(missing), today=lambda: TODAY, index_exists=missing.exists
    )
    assert service.list(InvoiceListQuery(base=InvoiceQuery())) == InvoiceListPage((), 0, 0)
    assert service.totals(InvoiceListQuery(base=InvoiceQuery())).lines == ()


def _mixed_index(db_path: Path) -> None:
    """Two XML invoices, PDFs with missing and read values, a scan and two copies."""

    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "x1.xml", serial="AA", number="1", total="300", day=date(2026, 3, 1))
        xml_invoice(conn, "x2.xml", serial="BB", number="2", total="50", day=date(2026, 2, 1))
        pdf_invoice(conn, "p1.pdf", invoice_record(serial="CC", number="3", total=Decimal(120)))
        pdf_invoice(conn, "p2.pdf", invoice_record(number=None, total=None, day=None))
        pdf_invoice(
            conn,
            "p3.pdf",
            invoice_record(serial="DD", number="4", total=Decimal(70), seller_tax=None),
        )
        pdf_invoice(
            conn,
            "p4.pdf",
            invoice_record(
                serial="DD",
                number="4",
                total=Decimal(70),
                seller_tax=None,
                levels={"invoice_serial": FieldLevel.CHECK},
            ),
            content_hash="p4",
        )
        pdf_invoice(
            conn,
            "s1.pdf",
            invoice_record(serial="CC", number="3", total=Decimal(120), source=RecordSource.SCAN),
        )

    _with(db_path, build)


def test_pages_of_every_sort_give_each_row_once_in_order(db_path: Path) -> None:
    _mixed_index(db_path)
    for sort in InvoiceSort:
        full = _listed(db_path, InvoiceQuery(sort=sort, limit=1000))
        assert len(full) == len(set(full)) == 7
        collected: list[Key] = []
        for offset in range(0, 8, 2):
            page = _service(db_path).list(
                InvoiceListQuery(base=InvoiceQuery(sort=sort, limit=2, offset=offset))
            )
            collected.extend((row.source, row.id) for row in page.items)
            assert page.total == 7
        assert collected == full, sort


def test_sort_puts_missing_values_last(db_path: Path) -> None:
    _mixed_index(db_path)
    ascending = _service(db_path).list(
        InvoiceListQuery(base=InvoiceQuery(sort=InvoiceSort.DATE_ASC))
    )
    descending = _service(db_path).list(
        InvoiceListQuery(base=InvoiceQuery(sort=InvoiceSort.DATE_DESC))
    )
    assert ascending.items[-1].issue_date is None
    assert descending.items[-1].issue_date is None


def test_filters_apply_to_both_parts(db_path: Path) -> None:
    _mixed_index(db_path)
    by_seller = _listed(db_path, InvoiceQuery(seller="SELLER", limit=1000))
    assert len(by_seller) == 7
    assert _listed(db_path, InvoiceQuery(seller="other", limit=1000)) == []
    assert _listed(db_path, InvoiceQuery(tax_code=TAX_C, limit=1000)) == []
    dated = _sources(db_path, InvoiceQuery(date_from=date(2026, 2, 15), date_to=date(2026, 3, 31)))
    assert dated == [InvoiceSource.XML]
    big = _sources(db_path, InvoiceQuery(total_min=Decimal(100), limit=1000))
    assert InvoiceSource.XML in big and InvoiceSource.PDF in big


def test_xml_only_equals_the_invoice_service(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        for index in range(12):
            xml_invoice(
                conn,
                f"x{index}.xml",
                serial=f"S{index % 3}",
                number=str(index),
                seller=f"Seller {index % 4}",
                total=str(10 + index * 7),
                day=date(2026, 1 + index % 5, 1 + index),
            )

    _with(db_path, build)
    legacy = InvoiceService(
        lambda: open_migrated_index(db_path), today=lambda: TODAY, index_exists=db_path.exists
    )
    xml_only = frozenset({InvoiceSource.XML})
    for sort in InvoiceSort:
        for base in (
            InvoiceQuery(sort=sort, limit=1000),
            InvoiceQuery(sort=sort, limit=1000, seller="seller 1"),
            InvoiceQuery(sort=sort, limit=1000, total_min=Decimal(40), total_max=Decimal(90)),
        ):
            expected = legacy.list(base)
            page = _service(db_path).list(InvoiceListQuery(base=base, sources=xml_only))
            assert [row.id for row in page.items] == [item.id for item in expected.items]
            assert page.total == expected.total
    expected_totals = legacy.totals(InvoiceQuery(limit=1000))
    report = _service(db_path).totals(InvoiceListQuery(base=InvoiceQuery(), sources=xml_only))
    assert len(report.lines) == len(expected_totals) == 1
    line, expected = report.lines[0], expected_totals[0]
    assert (line.count, line.subtotal, line.vat_total, line.total) == (
        expected.count,
        expected.subtotal,
        expected.vat_total,
        expected.total,
    )


def _contract_view(db: Path) -> tuple[object, ...]:
    """Contract list, totals and copy counts of the index at ``db``."""
    service = ContractService(lambda: open_migrated_index(db), index_exists=db.exists)
    page = service.list(ContractQuery(limit=1000))
    rows = tuple((item.summary.id, item.summary.copies, item.summary.value) for item in page.items)
    totals = tuple(
        (line.currency, line.count, line.total, line.to_check, line.copies)
        for line in service.totals(ContractQuery())
    )
    return page.total, rows, totals


def test_contracts_keep_their_list_totals_and_copies_beside_invoices(db_path: Path) -> None:
    def contracts(conn: sqlite3.Connection) -> None:
        for name, digest in (("c1.pdf", "hash-c1"), ("c2.pdf", "hash-c2")):
            file_id = pdf_file(conn, name, digest)
            store(conn, file_id, digest, full_contract(number="HD-001"))
        store(conn, pdf_file(conn, "c3.pdf", "hash-c3"), "hash-c3", full_contract(number="HD-009"))

    _with(db_path, contracts)
    before = _contract_view(db_path)
    assert before[0] == 3

    def invoices(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "a.xml")
        pdf_invoice(conn, "a.pdf", invoice_record())
        pdf_invoice(conn, "b.pdf", invoice_record(number=None))

    _with(db_path, invoices)
    assert _contract_view(db_path) == before


def test_linked_pdf_in_another_folder_is_hidden_by_its_content_until_unlinked(
    db_path: Path,
) -> None:
    """The field pass skips a linked PDF, so only the content of the other copy is there."""
    holder: dict[str, int] = {}

    def build(conn: sqlite3.Connection) -> None:
        holder["linked"] = pdf_file(conn, "linked/a.pdf", "same-content")
        pdf_invoice(
            conn, "other/b.pdf", invoice_record(serial="C24TAB"), content_hash="same-content"
        )
        xml_invoice(conn, "x.xml", pdf_file_id=holder["linked"])

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}

    def unlink(conn: sqlite3.Connection) -> None:
        conn.execute("UPDATE invoices SET pdf_file_id = NULL, pdf_link = 'none'")

    _with(db_path, unlink)
    assert sorted(_sources(db_path)) == [InvoiceSource.PDF, InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (2, Decimal(200), 0, 0)}


@pytest.mark.parametrize("pdf_count", [2, 3])
def test_several_pdfs_matching_one_xml_are_one_row_and_one_sum(
    db_path: Path, pdf_count: int
) -> None:
    def build(conn: sqlite3.Connection) -> None:
        xml_invoice(conn, "x.xml")
        conn.execute("UPDATE invoices SET pdf_link = 'several'")
        for index in range(pdf_count):
            source = RecordSource.SCAN if index % 2 else RecordSource.TEXT
            pdf_invoice(conn, f"p{index}.pdf", invoice_record(source=source))

    _with(db_path, build)
    assert _sources(db_path) == [InvoiceSource.XML]
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 0)}


@pytest.mark.parametrize("subtotal_first", [True, False])
def test_a_missing_subtotal_agrees_with_the_value_that_is_there(
    db_path: Path, subtotal_first: bool
) -> None:
    with_subtotal = ("a.pdf", invoice_record(subtotal=Decimal(90)))
    without = ("b.pdf", invoice_record())
    members = [with_subtotal, without] if subtotal_first else [without, with_subtotal]

    def build(conn: sqlite3.Connection) -> None:
        for name, record in members:
            pdf_invoice(conn, name, record)

    _with(db_path, build)
    assert _totals(db_path) == {"VND": (1, Decimal(100), 0, 1)}
    report = _service(db_path).totals(InvoiceListQuery(base=InvoiceQuery()))
    assert report.lines[0].subtotal == Decimal(90)


def test_three_members_of_which_two_really_differ_are_to_check(db_path: Path) -> None:
    def build(conn: sqlite3.Connection) -> None:
        pdf_invoice(conn, "a.pdf", invoice_record(subtotal=Decimal(90)))
        pdf_invoice(conn, "b.pdf", invoice_record(subtotal=Decimal(80)))
        pdf_invoice(conn, "c.pdf", invoice_record())

    _with(db_path, build)
    assert _totals(db_path) == {"VND": (0, Decimal(0), 1, 2)}
