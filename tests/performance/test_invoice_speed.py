"""Speed of the e-invoice pipeline (M13-T13): indexing XML and listing invoices (slow tests).

(a) 5,000 generated bulk e-invoices (plus the good, broken and bad sets, and their PDFs) are
indexed in a fresh index; the run must finish within ``INDEX_BUDGET_SECONDS``. (b) 50,000
synthetic invoices are inserted through the repository in batches, generated rows only, no XML;
30 mixed list queries (seller filter, amount range, dates or quick period, every sort order) run
through ``InvoiceService.list`` and their 95th percentile must stay under the M11 search budget.
Both tests print the measured numbers. No real document is read.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from time import perf_counter
from typing import Final

import pytest
from tests.performance.test_index_perf import P95, percentile

from docsearch.accuracy.einvoice_observe import FAILED_OUTCOMES
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, FileState, RunKind
from docsearch.domain.invoice import EInvoice, InvoiceSort
from docsearch.domain.invoice_query import InvoiceQuery
from docsearch.domain.models import FileRecord
from docsearch.domain.search_spec import Period
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.invoices.checks import CheckContext, builtin_check_registry
from docsearch.services.indexing import IndexingService
from docsearch.services.invoices import InvoiceService
from docsearch_testkit.einvoice_cases import bulk_cases
from docsearch_testkit.einvoice_gen import generate_einvoices

pytestmark = pytest.mark.slow

INDEX_COUNT: Final = 5000
INDEX_BUDGET_SECONDS: Final = 600.0
LIST_INVOICES: Final = 50_000
LIST_QUERIES: Final = 30
LIST_P95_BUDGET_SECONDS: Final = 0.2
BATCH: Final = 1000
SEED: Final = 13
ROOT: Final = Path("D:/Hoa don/synthetic")
MTIME_NS: Final = 1_700_000_000 * 1_000_000_000
PERIODS: Final = (Period.THIS_YEAR, Period.LAST_YEAR, Period.THIS_QUARTER)
SORTS: Final = tuple(InvoiceSort)


def _insert_batch(uow: UnitOfWork, invoices: Sequence[EInvoice], start: int) -> None:
    """Insert one batch: a file row and the invoice rows (with checks) for each invoice."""
    checks = builtin_check_registry()
    root_id = uow.files.ensure_root(ROOT)
    for offset, invoice in enumerate(invoices, start=start):
        record = uow.files.add(
            root_id,
            FileRecord(
                path=ROOT / f"bulk_{offset:06d}.xml",
                size=2048,
                mtime_ns=MTIME_NS,
                kind=FileKind.EINVOICE,
                state=FileState.COMPLETE,
            ),
        )
        if record.id is None:
            raise AssertionError("the file row has no id")
        flags = checks.run(invoice, CheckContext(today=date.today()))
        uow.invoices.replace_for_file(record.id, invoice, flags)


def _insert_invoices(db: Path, invoices: Sequence[EInvoice]) -> None:
    """Write ``invoices`` to the index at ``db`` in batches, one transaction per batch."""
    conn = open_migrated_index(db)
    try:
        for start in range(0, len(invoices), BATCH):
            with UnitOfWork(conn) as uow:
                _insert_batch(uow, invoices[start : start + BATCH], start)
    finally:
        conn.close()


def _mixed_queries(invoices: Sequence[EInvoice]) -> list[InvoiceQuery]:
    """Thirty list queries: seller filter, amount range, dates or quick period, rotating sorts."""
    rng = random.Random(SEED)
    queries: list[InvoiceQuery] = []
    for index in range(LIST_QUERIES):
        sort = SORTS[index % len(SORTS)]
        kind = index % 3
        if kind == 0:
            seller = invoices[rng.randrange(len(invoices))].seller.name
            queries.append(InvoiceQuery(seller=seller, sort=sort))
            continue
        if kind == 1:
            first = invoices[rng.randrange(len(invoices))].total
            second = invoices[rng.randrange(len(invoices))].total
            low, high = sorted((first, second))
            queries.append(InvoiceQuery(total_min=low, total_max=high, sort=sort))
            continue
        if index % 2 == 0:
            queries.append(InvoiceQuery(period=PERIODS[index % len(PERIODS)], sort=sort))
            continue
        first_date = invoices[rng.randrange(len(invoices))].issue_date
        second_date = invoices[rng.randrange(len(invoices))].issue_date
        date_from, date_to = sorted((first_date, second_date))
        queries.append(InvoiceQuery(date_from=date_from, date_to=date_to, sort=sort))
    return queries


def test_five_thousand_einvoices_index_within_budget(tmp_path: Path) -> None:
    root = tmp_path / "einvoices"
    generated_at = perf_counter()
    dataset = generate_einvoices(root, count=INDEX_COUNT)
    generate_seconds = perf_counter() - generated_at
    db = tmp_path / "index.db"
    service = IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db))

    started = perf_counter()
    summary = service.run(RunKind.MANUAL)
    index_seconds = perf_counter() - started

    failed_expected = sum(1 for item in dataset.files if item.expected in FAILED_OUTCOMES)
    print(
        f"\nEINVOICE INDEX files={len(dataset.files)} generate_s={generate_seconds:.1f} "
        f"index_s={index_seconds:.1f} failed={summary.failed}"
    )
    assert summary.failed == failed_expected
    assert summary.new + summary.failed > 0
    assert index_seconds < INDEX_BUDGET_SECONDS


def test_fifty_thousand_invoice_list_p95_within_budget(tmp_path: Path) -> None:
    db = tmp_path / "index.db"
    invoices = [case.invoice for case in bulk_cases(random.Random(SEED), LIST_INVOICES)]
    started = perf_counter()
    _insert_invoices(db, invoices)
    insert_seconds = perf_counter() - started

    service = InvoiceService(
        lambda: open_migrated_index(db),
        today=date.today,
        index_exists=db.exists,
    )
    queries = _mixed_queries(invoices)
    service.list(queries[0])  # warm-up, not timed
    samples: list[float] = []
    totals: list[int] = []
    for query in queries:
        started = perf_counter()
        page = service.list(query)
        samples.append(perf_counter() - started)
        totals.append(page.total)

    p95 = percentile(samples, P95)
    print(
        f"\nEINVOICE LIST invoices={LIST_INVOICES} insert_s={insert_seconds:.1f} "
        f"queries={len(samples)} p95_s={p95:.4f} max_s={max(samples):.4f} "
        f"rows_matched_min={min(totals)} rows_matched_max={max(totals)}"
    )
    assert len(samples) == LIST_QUERIES
    assert max(totals) > 0
    assert p95 < LIST_P95_BUDGET_SECONDS
