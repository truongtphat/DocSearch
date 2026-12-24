"""Speed of the combined invoice list (M15-T28): 25,000 XML invoices and 25,000 PDF records (slow).

Two data sets, built from the same 25,000 invoices. In the first, every PDF is hidden: it has an
XML invoice with its identity (2,500 scans copy text PDFs). In the second, a copy of the first
without the even-numbered XML invoices: half of the PDFs have no XML and show as rows (12,500).
Each set is read with every sort and with a seller filter, a total range and a date range, and
with "flagged only" (5 % of the PDF and scan records have a failed check, M15-T29); the
95th percentile of one page plus its count must stay under ``P95_BUDGET_SECONDS`` for both sets.
The expected totals of the unfiltered list are asserted, and the plan of the hiding condition must
search indexes only. All names, numbers and tax codes are generated.
"""

from __future__ import annotations

import random
import shutil
import sqlite3
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from typing import Final

import pytest
from tests.performance.test_index_perf import P95, percentile
from tests.unit.index.invoice_list_support import invoice_record

from docsearch.domain.document_fields import DocumentRecord, RecordSource
from docsearch.domain.enums import FileKind, FileState
from docsearch.domain.invoice import EInvoice, InvoiceFlag, InvoiceSort, Party
from docsearch.domain.invoice_list import ALL_SOURCES, InvoiceListQuery
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.models import FileRecord
from docsearch.index.invoice_filters import InvoiceCriteria
from docsearch.index.invoice_list_queries import HIDDEN, page_query, plan_of
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.invoice_list import InvoiceListService

pytestmark = pytest.mark.slow

COUNT: Final = 25_000
P95_BUDGET_SECONDS: Final = 0.2
BATCH: Final = 1000
SEED: Final = 28
ROOT: Final = Path("Synthetic/invoice-list")
MTIME_NS: Final = 1_700_000_000 * 1_000_000_000
SELLERS: Final = tuple(f"Seller Company {index:02d}" for index in range(40))
TAX_CODES: Final = tuple(f"9900{index:06d}" for index in range(40))
LINKED: Final = 5000
HALF_VISIBLE_PDFS: Final = 12_500
SORTS: Final = tuple(InvoiceSort)
TODAY: Final = date(2026, 6, 1)
FLAG_EVERY: Final = 20  # one PDF or scan record in twenty (5 %) has a failed invoice check
FLAG: Final = InvoiceFlag("total", "invoice.flag.total")


def _xml_of(rng: random.Random, index: int) -> EInvoice:
    """An invented e-invoice; invoice ``index`` has the identity of PDF ``index`` when hidden."""
    seller = index % len(SELLERS)
    total = Decimal(rng.randrange(10_000, 900_000)) / Decimal(100)
    return EInvoice(
        form="1",
        serial=f"S{index % 17:02d}",
        number=str(index),
        issue_date=date(2024, 1, 1) + timedelta(days=rng.randrange(900)),
        currency="VND",
        seller=Party(SELLERS[seller], TAX_CODES[seller]),
        buyer=Party("Buyer Company", "9000000009"),
        lines=(),
        rate_summaries=(),
        subtotal=total,
        vat_total=Decimal(0),
        discount_total=None,
        total=total,
        total_in_words=None,
    )


def _pdf_record(invoice: EInvoice, rng: random.Random, source: RecordSource) -> DocumentRecord:
    """The PDF record of ``invoice``: its identity read sure, the amount and the date too."""
    return invoice_record(
        serial=invoice.serial,
        number=invoice.number,
        seller=invoice.seller.name,
        seller_tax=invoice.seller.tax_code,
        total=invoice.total,
        day=invoice.issue_date,
        source=source,
        subtotal=None if rng.random() < 0.5 else invoice.total,
    )


def _insert_xml(uow: UnitOfWork, invoices: Sequence[EInvoice], start: int) -> None:
    root_id = uow.files.ensure_root(ROOT)
    for offset, invoice in enumerate(invoices, start=start):
        record = uow.files.add(
            root_id,
            FileRecord(
                path=ROOT / f"x_{offset:06d}.xml",
                size=2048,
                mtime_ns=MTIME_NS,
                kind=FileKind.EINVOICE,
                state=FileState.COMPLETE,
            ),
        )
        if record.id is None:
            raise AssertionError("the file row has no id")
        uow.invoices.replace_for_file(record.id, invoice, ())


def _insert_pdfs(
    uow: UnitOfWork, records: Sequence[tuple[str, DocumentRecord]], start: int
) -> None:
    root_id = uow.files.ensure_root(ROOT)
    for offset, (name, record) in enumerate(records, start=start):
        file_record = uow.files.add(
            root_id,
            FileRecord(
                path=ROOT / f"{name}_{offset:06d}.pdf",
                size=2048,
                mtime_ns=MTIME_NS,
                kind=FileKind.PDF,
                state=FileState.COMPLETE,
                hash=f"hash-{offset}",
            ),
        )
        if file_record.id is None:
            raise AssertionError("the file row has no id")
        record_id = uow.fields.replace_for_file(file_record.id, f"hash-{offset}", record)
        if offset % FLAG_EVERY == 0:  # 5 % of the PDF and scan records have a failed check
            uow.record_flags.replace(record_id, (FLAG,))


def _build_index(db: Path) -> None:
    """25,000 XML invoices, then 22,500 text PDFs (half of them hidden) and 2,500 scans."""
    rng = random.Random(SEED)
    invoices = [_xml_of(rng, index) for index in range(COUNT)]
    pdfs = [
        (f"p{index}", _pdf_record(invoices[index], rng, RecordSource.TEXT))
        for index in range(COUNT - 2500)
    ]
    scans = [
        (f"s{index}", _pdf_record(invoices[index], rng, RecordSource.SCAN)) for index in range(2500)
    ]
    conn = open_migrated_index(db)
    try:
        for start in range(0, COUNT, BATCH):
            with UnitOfWork(conn) as uow:
                _insert_xml(uow, invoices[start : start + BATCH], start)
        records = pdfs + scans
        for start in range(0, len(records), BATCH):
            with UnitOfWork(conn) as uow:
                _insert_pdfs(uow, records[start : start + BATCH], start)
        _link_first_invoices(conn)
    finally:
        conn.close()


def _link_first_invoices(conn: sqlite3.Connection) -> None:
    """Link the first XML invoices to their PDFs (the stem link of M13-T07)."""
    with UnitOfWork(conn):
        for index in range(LINKED):
            conn.execute(
                "UPDATE invoices SET pdf_file_id = (SELECT id FROM files WHERE path = ?), "
                "pdf_link = 'stem' WHERE file_id = (SELECT id FROM files WHERE path = ?)",
                (str(ROOT / f"p{index}_{index:06d}.pdf"), str(ROOT / f"x_{index:06d}.xml")),
            )


def _half_without_xml(source: Path, target: Path) -> None:
    """A copy of ``source`` without the even-numbered XML invoices: their PDFs have none now."""
    shutil.copyfile(source, target)
    conn = open_migrated_index(target)
    try:
        conn.execute("DELETE FROM invoices WHERE CAST(number AS INTEGER) % 2 = 0")
        conn.commit()
    finally:
        conn.close()


def _queries() -> list[InvoiceListQuery]:
    """Every sort with no filter, a seller filter, a total range and a date range; two pages."""
    found: list[InvoiceListQuery] = []
    for sort in SORTS:
        for offset in (0, 200):
            found.append(InvoiceListQuery(base=InvoiceQuery(sort=sort, limit=100, offset=offset)))
            found.append(
                InvoiceListQuery(
                    base=InvoiceQuery(sort=sort, limit=100, offset=offset, seller="company 07")
                )
            )
            found.append(
                InvoiceListQuery(
                    base=InvoiceQuery(
                        sort=sort,
                        limit=100,
                        offset=offset,
                        total_min=Decimal(1000),
                        total_max=Decimal(3000),
                    )
                )
            )
            found.append(
                InvoiceListQuery(
                    base=InvoiceQuery(
                        sort=sort,
                        limit=100,
                        offset=offset,
                        date_from=date(2025, 1, 1),
                        date_to=date(2025, 6, 30),
                    )
                )
            )
            found.append(
                InvoiceListQuery(
                    base=InvoiceQuery(sort=sort, limit=100, offset=offset, flagged_only=True)
                )
            )
            found.append(
                InvoiceListQuery(
                    base=InvoiceQuery(
                        sort=sort,
                        limit=100,
                        offset=offset,
                        flagged_only=True,
                        total_min=Decimal(1000),
                        total_max=Decimal(3000),
                    )
                )
            )
    return found


def _service(db: Path) -> InvoiceListService:
    return InvoiceListService(
        lambda: open_migrated_index(db), today=lambda: TODAY, index_exists=db.exists
    )


def _measure(label: str, db: Path, expected_total: int) -> float:
    """Time every query of the set (one warm-up first); print and return the p95 in seconds."""
    service = _service(db)
    queries = _queries()
    service.list(queries[0])  # warm-up, not timed
    samples: list[float] = []
    matched: list[int] = []
    for query in queries:
        started = perf_counter()
        page = service.list(query)
        samples.append(perf_counter() - started)
        matched.append(page.total)
    p95 = percentile(samples, P95)
    everything = service.list(InvoiceListQuery(base=InvoiceQuery(limit=1)))
    assert everything.total == expected_total, label
    started = perf_counter()
    report = service.totals(InvoiceListQuery(base=InvoiceQuery()))
    totals_seconds = perf_counter() - started
    print(
        f"\nINVOICE LIST {label} queries={len(samples)} p95_s={p95:.4f} "
        f"max_s={max(samples):.4f} matched_min={min(matched)} matched_max={max(matched)} "
        f"all_total={everything.total} totals_s={totals_seconds:.4f} "
        f"totals_lines={len(report.lines)} without_currency={report.without_currency}"
    )
    assert max(matched) > 0
    return p95


def _assert_plan_searches_indexes(db: Path) -> None:
    plan_conn = open_migrated_index(db)
    try:
        for criteria in (InvoiceCriteria(), InvoiceCriteria(flagged_only=True)):
            sql, params = page_query(
                plan_of(criteria, ALL_SOURCES, needs_checking=False),
                InvoiceSort.DATE_DESC,
                100,
                0,
            )
            assert HIDDEN in sql
            details = [
                str(row[3])
                for row in plan_conn.execute(f"EXPLAIN QUERY PLAN {sql}", params).fetchall()
            ]
            assert not any(detail.startswith("SCAN h") for detail in details), details
            assert not any(detail.startswith("SCAN f") for detail in details), details
    finally:
        plan_conn.close()


def test_page_and_count_p95_within_budget_for_both_data_sets(tmp_path: Path) -> None:
    all_hidden = tmp_path / "all_hidden.db"
    started = perf_counter()
    _build_index(all_hidden)
    build_seconds = perf_counter() - started
    half_missing = tmp_path / "half_missing.db"
    _half_without_xml(all_hidden, half_missing)
    print(f"\nINVOICE LIST build_s={build_seconds:.1f}")
    _assert_plan_searches_indexes(all_hidden)
    # every PDF hidden: the list is the XML invoices only
    p95_hidden = _measure("all PDFs hidden", all_hidden, COUNT)
    # half of the PDFs visible: the XML half and the visible PDFs
    p95_visible = _measure("half PDFs without XML", half_missing, COUNT // 2 + HALF_VISIBLE_PDFS)
    assert p95_hidden < P95_BUDGET_SECONDS
    assert p95_visible < P95_BUDGET_SECONDS
