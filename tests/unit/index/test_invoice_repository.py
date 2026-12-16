"""The invoice tables: migration, round trip, writes, cascade, filters, sorts, totals, plans.

All data is synthetic. Tax codes are invalid literals; they need not pass the checksum here.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from docsearch.domain.invoice import (
    EInvoice,
    InvoiceFlag,
    InvoiceLine,
    InvoiceSort,
    InvoiceSummary,
    Party,
    RateSummary,
    StoredInvoice,
)
from docsearch.index.codec import inserted_row_id
from docsearch.index.db import TransactionError, connect
from docsearch.index.invoice_repository import InvoiceRepository
from docsearch.index.migrate import (
    apply_migrations,
    current_version,
    discover_migrations,
    open_migrated_index,
)
from docsearch.index.unit_of_work import UnitOfWork

T_SAVED = "2026-03-01T09:00:00.000000+00:00"
FLAG_TAX = InvoiceFlag("tax_code", "invoice.flag.tax_code", (("expected", "10"), ("found", "11")))
FLAG_TOTAL = InvoiceFlag("total", "invoice.flag.total", (("expected", "1250500"), ("found", "1")))

# A USD invoice with three lines (one discount line), two VAT rates, a KCT line and a rate.
BASE = EInvoice(
    form="1",
    serial="C26TAA",
    number="0000123",
    issue_date=date(2026, 3, 4),
    currency="USD",
    seller=Party("Công ty TNHH Sao Mai Hư Cấu", "9900000001", "1 Đường Giả Định, Quận Ảo"),
    buyer=Party("Công ty Cổ phần Mẫu Thử", "9900000002", "2 Phố Mẫu", "Trần Thị Mẫu"),
    lines=(
        InvoiceLine(
            1,
            "Dịch vụ tư vấn",
            "Gói",
            Decimal("2"),
            Decimal("600.25"),
            None,
            Decimal("1200.50"),
            "10%",
        ),
        InvoiceLine(
            2,
            "Phí dịch vụ KCT",
            "Lần",
            Decimal("1"),
            Decimal("50.00"),
            None,
            Decimal("50.00"),
            "KCT",
        ),
        InvoiceLine(
            None,
            "Chiết khấu thương mại",
            None,
            None,
            None,
            None,
            Decimal("0.25"),
            "10%",
            is_discount_line=True,
        ),
    ),
    rate_summaries=(
        RateSummary("10%", Decimal("1200.25"), Decimal("120.03")),
        RateSummary("KCT", Decimal("50.00"), None),
    ),
    subtotal=Decimal("1250.50"),
    vat_total=Decimal("120.03"),
    discount_total=Decimal("0.25"),
    total=Decimal("1250.50"),
    total_in_words="Một nghìn hai trăm năm mươi đô la Mỹ năm mươi cent",
    exchange_rate=Decimal("24500.00"),
    signing_date=date(2026, 3, 5),
    tax_authority_code="M1-26-00000-00000",
    signature_present=True,
)


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_migrated_index(tmp_path / "index.db")
    yield db
    db.close()


def _root_id(conn: sqlite3.Connection) -> int:
    row = conn.execute("SELECT id FROM roots ORDER BY id LIMIT 1").fetchone()
    if row is not None:
        return int(row[0])
    return inserted_row_id(conn.execute("INSERT INTO roots (path) VALUES ('Synthetic')"))


def _add_file(conn: sqlite3.Connection, path: str) -> int:
    root_id = _root_id(conn)
    cursor = conn.execute(
        "INSERT INTO files (root_id, path, size, mtime_ns, kind, state) "
        "VALUES (?, ?, 1, 1, 'xml', 'complete')",
        (root_id, path),
    )
    return inserted_row_id(cursor)


def _store(
    conn: sqlite3.Connection, file_id: int, invoice: EInvoice, flags: tuple[InvoiceFlag, ...] = ()
) -> int:
    with UnitOfWork(conn) as uow:
        return uow.invoices.replace_for_file(file_id, invoice, flags)


def _seed(
    conn: sqlite3.Connection, name: str, invoice: EInvoice, flags: tuple[InvoiceFlag, ...] = ()
) -> int:
    return _store(conn, _add_file(conn, f"synthetic/{name}.xml"), invoice, flags)


def _count(conn: sqlite3.Connection, table: str) -> int:
    row = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()
    assert row is not None
    return int(row[0])


# The eight arguments mirror the invoice columns; keyword-only calls would repeat them.
def _corpus(  # noqa: PLR0917
    seller: str,
    seller_tax: str,
    buyer: str,
    buyer_tax: str,
    issued: date,
    total: str,
    currency: str = "VND",
    vat: str = "0",
) -> EInvoice:
    amount, vat_amount = Decimal(total), Decimal(vat)
    return replace(
        BASE,
        seller=Party(seller, seller_tax, "Địa chỉ giả"),
        buyer=Party(buyer, buyer_tax, "Địa chỉ giả", "Người Mẫu"),
        issue_date=issued,
        currency=currency,
        exchange_rate=None,
        subtotal=amount - vat_amount,
        vat_total=vat_amount,
        discount_total=None,
        total=amount,
        lines=(),
        rate_summaries=(),
        total_in_words=None,
    )


def _seven(conn: sqlite3.Connection) -> list[int]:
    """Seven synthetic invoices, created in date order; returns their ids in that order."""
    rows = [
        _corpus(
            "Công ty TNHH Sao Mai Hư Cấu",
            "9900000001",
            "Công ty Cổ phần Mẫu Thử",
            "9900000002",
            date(2026, 1, 10),
            "1000000.00",
            vat="90909.55",
        ),
        _corpus(
            "Cửa hàng Hoa Hồng",
            "9900000003",
            "Công ty TNHH Sao Mai Hư Cấu",
            "9900000001",
            date(2026, 2, 1),
            "2500000",
        ),
        _corpus(
            "Công ty An Bình Giả",
            "9900000004",
            "Trần Thị Mẫu",
            "9900000005",
            date(2026, 2, 15),
            "1250.50",
            currency="USD",
        ),
        _corpus(
            "Cty 100% Ảo",
            "9900000006",
            "Công ty Cổ phần Mẫu Thử",
            "9900000002",
            date(2026, 3, 1),
            "3000000",
        ),
        _corpus(
            "Công ty An Bình Giả",
            "9900000004",
            "Công ty Cổ phần Mẫu Thử",
            "9900000002",
            date(2026, 3, 31),
            "1250000",
        ),
        _corpus(
            "Cửa hàng Hoa Hồng",
            "9900000003",
            "Trần Thị Mẫu",
            "9900000005",
            date(2026, 4, 1),
            "3000000",
        ),
        _corpus(
            "Công ty Tư Vấn Ảo",
            "9900000007",
            "Trần Thị Mẫu",
            "9900000005",
            date(2026, 4, 15),
            "750000",
        ),
    ]
    flags: dict[int, tuple[InvoiceFlag, ...]] = {1: (FLAG_TAX,), 4: (FLAG_TOTAL,)}
    return [
        _seed(conn, f"row-{index}", invoice, flags.get(index, ()))
        for index, invoice in enumerate(rows)
    ]


def _ids(conn: sqlite3.Connection, **filters: Any) -> set[int]:
    rows = UnitOfWork(conn).invoices.list_page(limit=100, **filters)
    return {row.id for row in rows}


def test_migration_from_version_10_keeps_data(tmp_path: Path) -> None:
    db_path = tmp_path / "index.db"
    steps = discover_migrations()
    before = connect(db_path)
    try:
        apply_migrations(before, steps[:10])
        assert current_version(before) == 10
        file_id = _add_file(before, "synthetic/old.txt")
        before.execute(
            "INSERT INTO pages (file_id, number, text_original, text_search, source) "
            "VALUES (?, 1, 'Synthetic text', 'synthetic text', 'text')",
            (file_id,),
        )
        before.execute(
            "INSERT INTO saved_searches (name, kind, query, mode, filters_json, created_at, "
            "last_used_at) VALUES ('Kept', 'saved', 'Example phrase', 'all', '{}', ?, ?)",
            (T_SAVED, T_SAVED),
        )
    finally:
        before.close()

    upgraded = open_migrated_index(db_path)
    try:
        assert current_version(upgraded) == len(steps)
        assert _count(upgraded, "saved_searches") == 1
        assert _count(upgraded, "pages") == 1
        tables = upgraded.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'invoices'"
        ).fetchone()
        assert tables is not None and int(tables[0]) == 1
    finally:
        upgraded.close()


def test_round_trip_exact(conn: sqlite3.Connection) -> None:
    file_id = _add_file(conn, "synthetic/round.xml")
    invoice_id = _store(conn, file_id, BASE, (FLAG_TAX, FLAG_TOTAL))

    stored = InvoiceRepository(conn, str.lower).get_by_file(file_id)

    assert stored == StoredInvoice(invoice_id, file_id, BASE, (FLAG_TAX, FLAG_TOTAL))
    assert stored is not None and str(stored.invoice.total) == "1250.50"
    assert str(stored.invoice.exchange_rate) == "24500.00"
    assert stored.invoice.lines[2].is_discount_line is True
    assert stored.invoice.rate_summaries[1].vat_amount is None


def test_get_unknown_returns_none(conn: sqlite3.Connection) -> None:
    repo = InvoiceRepository(conn, str.lower)
    assert repo.get(999) is None
    assert repo.get_by_file(999) is None


def test_replace_replaces_lines_and_flags(conn: sqlite3.Connection) -> None:
    file_id = _add_file(conn, "synthetic/replace.xml")
    _store(conn, file_id, BASE, (FLAG_TAX, FLAG_TOTAL))
    smaller = replace(BASE, lines=BASE.lines[:1], rate_summaries=BASE.rate_summaries[:1])

    new_id = _store(conn, file_id, smaller)

    stored = InvoiceRepository(conn, str.lower).get_by_file(file_id)
    assert stored is not None and stored.id == new_id
    assert stored.invoice == smaller and stored.flags == ()
    assert _count(conn, "invoices") == 1
    assert _count(conn, "invoice_lines") == 1
    assert _count(conn, "invoice_rates") == 1
    assert _count(conn, "invoice_flags") == 0


def test_delete_with_file_cascades(conn: sqlite3.Connection) -> None:
    file_id = _add_file(conn, "synthetic/cascade.xml")
    _store(conn, file_id, BASE, (FLAG_TAX,))

    conn.execute("DELETE FROM files WHERE id = ?", (file_id,))

    for table in ("invoices", "invoice_lines", "invoice_rates", "invoice_flags"):
        assert _count(conn, table) == 0, table


def test_delete_for_file_reports_whether_one_existed(conn: sqlite3.Connection) -> None:
    file_id = _add_file(conn, "synthetic/delete.xml")
    _store(conn, file_id, BASE)
    repo = InvoiceRepository(conn, str.lower)

    assert repo.delete_for_file(file_id) is True
    assert repo.delete_for_file(file_id) is False
    assert _count(conn, "invoice_lines") == 0


def test_replace_needs_a_transaction(conn: sqlite3.Connection) -> None:
    file_id = _add_file(conn, "synthetic/no-tx.xml")
    repo = InvoiceRepository(conn, str.lower)

    with pytest.raises(TransactionError):
        repo.replace_for_file(file_id, BASE, ())

    assert _count(conn, "invoices") == 0


def test_filter_by_seller_substring_without_accents(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    assert _ids(conn, seller="sao mai") == {ids[0]}
    assert _ids(conn, seller="SAO MAI") == {ids[0]}
    assert _ids(conn, seller="100%") == {ids[3]}
    assert _ids(conn, seller="_") == set()


def test_filter_by_buyer(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    assert _ids(conn, buyer="sao mai") == {ids[1]}
    assert _ids(conn, buyer="tran thi mau") == {ids[2], ids[5], ids[6]}


def test_filter_by_tax_code_matches_seller_or_buyer(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    assert _ids(conn, tax_code="9900000001") == {ids[0], ids[1]}
    assert _ids(conn, tax_code="9900 0000 01") == {ids[0], ids[1]}
    assert _ids(conn, tax_code="9900000") == set()


def test_tax_code_as_written_round_trips_and_is_found_without_spaces(
    conn: sqlite3.Connection,
) -> None:
    spaced = replace(BASE, seller=Party(BASE.seller.name, "0101 234 567", BASE.seller.address))
    file_id = _add_file(conn, "synthetic/spaced-tax.xml")
    _store(conn, file_id, spaced)

    stored = InvoiceRepository(conn, str.lower).get_by_file(file_id)

    assert stored is not None and stored.invoice.seller.tax_code == "0101 234 567"
    found = UnitOfWork(conn).invoices.list_page(tax_code="0101234567")
    assert [row.id for row in found] == [stored.id]
    assert _ids(conn, tax_code="0101 234 567") == {stored.id}


def test_filter_by_date_range_is_inclusive(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    assert _ids(conn, date_from=date(2026, 2, 1), date_to=date(2026, 3, 1)) == {
        ids[1],
        ids[2],
        ids[3],
    }
    assert _ids(conn, date_from=date(2026, 4, 15)) == {ids[6]}


def test_filter_by_total_range_is_inclusive(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    found = _ids(conn, total_min=Decimal("1250000"), total_max=Decimal("3000000"))
    assert found == {ids[1], ids[3], ids[4], ids[5]}


def test_filter_by_currency(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    assert _ids(conn, currency="usd") == {ids[2]}


def test_filter_flagged_only_and_flag_codes(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    rows = UnitOfWork(conn).invoices.list_page(flagged_only=True, sort=InvoiceSort.DATE_ASC)
    assert [row.id for row in rows] == [ids[1], ids[4]]
    assert rows[0].flag_codes == ("tax_code",)
    assert rows[1].flag_codes == ("total",)


def test_sorts_are_stable(conn: sqlite3.Connection) -> None:
    ids = _seven(conn)
    repo = UnitOfWork(conn).invoices
    assert [row.id for row in repo.list_page(limit=100)] == list(reversed(ids))
    for sort in InvoiceSort:
        full = [row.id for row in repo.list_page(sort=sort, limit=100)]
        paged: list[int] = []
        for offset in range(0, len(ids), 2):
            page: tuple[InvoiceSummary, ...] = repo.list_page(sort=sort, limit=2, offset=offset)
            paged.extend(row.id for row in page)
        assert sorted(full) == sorted(ids), sort
        assert paged == full, sort


def test_totals_per_currency(conn: sqlite3.Connection) -> None:
    _seven(conn)
    repo = UnitOfWork(conn).invoices

    totals = repo.totals()

    assert [entry.currency for entry in totals] == ["USD", "VND"]
    usd, vnd = totals
    assert (usd.count, usd.total, usd.subtotal, usd.vat_total) == (
        1,
        Decimal("1250.50"),
        Decimal("1250.50"),
        Decimal("0"),
    )
    assert vnd.count == 6
    assert vnd.total == Decimal("11500000.00")
    assert vnd.vat_total == Decimal("90909.55")
    assert vnd.subtotal == Decimal("11409090.45")
    assert repo.count(currency="VND") == 6
    assert repo.count() == 7


def test_query_plans_use_indexes(conn: sqlite3.Connection) -> None:
    repo = UnitOfWork(conn).invoices
    for index in range(200):
        _seed(
            conn,
            f"bulk-{index}",
            _corpus(
                f"Đơn vị {index}",
                f"9900{index:06d}",
                "Công ty Mẫu",
                f"8800{index:06d}",
                date(2026, 1, 1) + timedelta(days=index),
                str(1000 + index * 10),
            ),
        )
    conn.execute("ANALYZE")

    tax_plan = _count_plan(conn, repo, tax_code="9900000150")
    date_plan = _count_plan(conn, repo, date_from=date(2026, 2, 1), date_to=date(2026, 3, 1))
    total_plan = _count_plan(conn, repo, total_min=Decimal("1500"), total_max=Decimal("1800"))

    assert "invoices_seller_tax" in tax_plan or "invoices_buyer_tax" in tax_plan, tax_plan
    assert "invoices_date" in date_plan, date_plan
    assert "invoices_total" in total_plan, total_plan


def _count_plan(conn: sqlite3.Connection, repo: InvoiceRepository, **filters: Any) -> str:
    """The query plan of the count statement the repository runs for ``filters``."""
    statements: list[str] = []
    conn.set_trace_callback(statements.append)
    try:
        repo.count(**filters)
    finally:
        conn.set_trace_callback(None)
    count_sql = next(sql for sql in statements if sql.startswith("SELECT COUNT(*)"))
    rows = conn.execute(f"EXPLAIN QUERY PLAN {count_sql}").fetchall()
    return " | ".join(str(row[3]) for row in rows)
