"""Speed of the contract list, the totals and the field pass (M15-T16): generated data (slow).

Three measurements, one line each in the output (run with ``-s``):

- the list: 50,000 generated contracts, written through the repository in batches of one
  transaction each; at least 30 page-and-count queries of every sort and of the filters (party,
  value range, date range, needs checking, and a combination), the first one not counted. The
  95th percentile must stay under ``P95_BUDGET_SECONDS``; the count of the unfiltered list and of
  the "needs checking" list are asserted;
- the totals of the same index: printed, the settled count asserted, no time limit;
- the field pass: 500 files with stored pages (page texts drawn once from the tuning contracts),
  read by a real ``FieldPass`` with the contract and the invoice reader under ``PeakRss``: the
  mean milliseconds per file, every file read, none failed, peak memory under ``PEAK_LIMIT_BYTES``.

Everything is generated and seeded; names and tax codes are fictional.
"""

from __future__ import annotations

import random
import sqlite3
from collections.abc import Sequence
from datetime import date, timedelta
from decimal import Decimal
from itertools import islice
from pathlib import Path
from time import perf_counter
from typing import Final

import pytest
from tests.accuracy.field_support import read, record
from tests.performance.rss import PeakRss
from tests.performance.test_index_perf import P95, percentile
from tests.unit.search._index_seed import make_page

from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_fields import (
    DocumentRecord,
    DocumentType,
    FieldLevel,
    RecordSource,
)
from docsearch.domain.document_lists import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    END_DATE,
    PARTY_NAME,
    PARTY_TAX_CODE,
    SIGNING_DATE,
    TITLE,
    ListSort,
)
from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import FileRecord, PageRecord
from docsearch.extractors.pdf import PdfExtractor
from docsearch.fields.base import RULES_VERSION, DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch.fields.invoices.reader import InvoiceReader
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.contracts import ContractService
from docsearch.services.field_pass import FieldPass
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.field_truth import Split, iter_fields

pytestmark = pytest.mark.slow

COUNT: Final = 50_000
NEEDS_CHECKING: Final = COUNT // 5  # one contract in five has a value to check
SETTLED: Final = COUNT - NEEDS_CHECKING
P95_BUDGET_SECONDS: Final = 0.2
BATCH: Final = 1000
SEED: Final = 16
ROOT: Final = Path("Synthetic/contract-list")
MTIME_NS: Final = 1_700_000_000 * 1_000_000_000
SELLERS: Final = tuple(f"Seller Company {index:02d}" for index in range(40))
TAX_CODES: Final = tuple(f"9900{index:06d}" for index in range(40))
BUYER: Final = "Buyer Company"
BUYER_TAX: Final = "9000000009"
TITLES: Final = ("Hợp đồng mua bán", "Hợp đồng dịch vụ", "Hợp đồng thuê nhà")
FILES: Final = 500
POOL: Final = 8  # tuning contracts whose pages are drawn once and reused for the files
PAGES_PER_FILE: Final = 5
PEAK_LIMIT_BYTES: Final = int(1.5 * 1024**3)


def _contract(rng: random.Random, index: int) -> DocumentRecord:
    """An invented contract; one in five has a contract value still to check."""
    seller = index % len(SELLERS)
    value = Decimal(rng.randrange(100_000, 90_000_000)) / Decimal(100)
    signed = date(2024, 1, 1) + timedelta(days=rng.randrange(900))
    level = FieldLevel.CHECK if index % 5 == 0 else FieldLevel.SURE
    return record(
        DocumentType.CONTRACT,
        read(TITLE, TITLES[index % len(TITLES)]),
        read(CONTRACT_NUMBER, f"HD-{index:06d}"),
        read(SIGNING_DATE, signed),
        read(END_DATE, signed + timedelta(days=rng.randrange(30, 1000))),
        read(CONTRACT_VALUE, value, level=level),
        read(CURRENCY, "VND"),
        read(PARTY_NAME, SELLERS[seller], 0),
        read(PARTY_TAX_CODE, TAX_CODES[seller], 0),
        read(PARTY_NAME, BUYER, 1),
        read(PARTY_TAX_CODE, BUYER_TAX, 1),
    )


def _insert_batch(conn: sqlite3.Connection, rng: random.Random, start: int, count: int) -> None:
    """One transaction: the files and the contract records of ``count`` contracts."""
    with UnitOfWork(conn) as uow:
        root_id = uow.files.ensure_root(ROOT)
        for index in range(start, start + count):
            file_record = uow.files.add(
                root_id,
                FileRecord(
                    path=ROOT / f"c_{index:06d}.pdf",
                    size=2048,
                    mtime_ns=MTIME_NS,
                    kind=FileKind.PDF,
                    state=FileState.COMPLETE,
                    hash=f"hash-{index}",
                ),
            )
            if file_record.id is None:
                raise AssertionError("the file row has no id")
            uow.fields.replace_for_file(file_record.id, f"hash-{index}", _contract(rng, index))


def _build_index(db: Path) -> None:
    rng = random.Random(SEED)
    conn = open_migrated_index(db)
    try:
        for start in range(0, COUNT, BATCH):
            _insert_batch(conn, rng, start, min(BATCH, COUNT - start))
    finally:
        conn.close()


def _service(db: Path) -> ContractService:
    return ContractService(lambda: open_migrated_index(db), index_exists=db.exists)


def _queries() -> list[ContractQuery]:
    """Every sort, six filters, two pages: 60 queries, all with a limit of 100."""
    found: list[ContractQuery] = []
    for sort in ListSort:
        for offset in (0, 200):
            found.extend(_filtered(sort, offset))
    return found


def _filtered(sort: ListSort, offset: int) -> list[ContractQuery]:
    """The six filter shapes of one sort and page; every shape is a limit of 100 rows."""
    return [
        ContractQuery(sort=sort, limit=100, offset=offset),
        ContractQuery(sort=sort, limit=100, offset=offset, party="company 07"),
        ContractQuery(
            sort=sort,
            limit=100,
            offset=offset,
            value_min=Decimal(10_000),
            value_max=Decimal(300_000),
        ),
        ContractQuery(
            sort=sort,
            limit=100,
            offset=offset,
            date_from=date(2025, 1, 1),
            date_to=date(2025, 6, 30),
        ),
        ContractQuery(sort=sort, limit=100, offset=offset, needs_checking=True),
        ContractQuery(
            sort=sort,
            limit=100,
            offset=offset,
            party="company 07",
            value_min=Decimal(10_000),
            value_max=Decimal(300_000),
            date_from=date(2025, 1, 1),
            date_to=date(2025, 6, 30),
        ),
    ]


def _time_queries(service: ContractService, queries: Sequence[ContractQuery]) -> list[float]:
    service.list(queries[0])  # warm-up, not counted
    samples: list[float] = []
    for query in queries:
        started = perf_counter()
        service.list(query)
        samples.append(perf_counter() - started)
    return samples


@pytest.fixture(scope="module")
def contract_index(tmp_path_factory: pytest.TempPathFactory) -> Path:
    db = tmp_path_factory.mktemp("contract_speed") / "index.db"
    started = perf_counter()
    _build_index(db)
    print(f"\nCONTRACT LIST build_s={perf_counter() - started:.1f} records={COUNT}")
    return db


def test_list_p95_within_budget_for_50000_contracts(contract_index: Path) -> None:
    service = _service(contract_index)
    queries = _queries()
    samples = _time_queries(service, queries)
    p95 = percentile(samples, P95)
    slowest = max(range(len(samples)), key=samples.__getitem__)
    everything = service.list(ContractQuery(limit=1))
    checking = service.list(ContractQuery(needs_checking=True, limit=1))
    print(
        f"\nCONTRACT LIST queries={len(samples)} p95_s={p95:.4f} "
        f"max_s={samples[slowest]:.4f} slowest_query={slowest} "
        f"all_total={everything.total} needs_checking_total={checking.total}"
    )
    assert everything.total == COUNT
    assert checking.total == NEEDS_CHECKING
    assert p95 < P95_BUDGET_SECONDS


def test_totals_of_50000_contracts(contract_index: Path) -> None:
    service = _service(contract_index)
    started = perf_counter()
    totals = service.totals(ContractQuery())
    seconds = perf_counter() - started
    settled = sum(item.count for item in totals)
    to_check = sum(item.to_check for item in totals)
    print(
        f"\nCONTRACT TOTALS totals_s={seconds:.4f} currencies={len(totals)} "
        f"settled={settled} to_check={to_check}"
    )
    assert settled == SETTLED
    assert to_check == NEEDS_CHECKING


def _tuning_pages(root: Path) -> list[tuple[PageRecord, ...]]:
    """Page texts of the tuning contracts (text layer), first five pages each, drawn once."""
    generate_contracts(root, seed=SEED, per_family=1, scans_per_family=0, splits=(Split.TUNING,))
    pools: list[tuple[PageRecord, ...]] = []
    for path, truth in iter_fields(root):
        if truth.doc_type is not DocumentType.CONTRACT or truth.source is not RecordSource.TEXT:
            continue
        pages = [
            make_page(page.number, page.text or "", source=TextSource.TEXT)
            for page in islice(PdfExtractor().iter_pages(path), PAGES_PER_FILE)
        ]
        pools.append(tuple(pages))
        if len(pools) == POOL:
            break
    if not pools:
        raise AssertionError("no tuning contract with a text layer was generated")
    return pools


def _field_pass_index(db: Path, pools: list[tuple[PageRecord, ...]]) -> None:
    rng = random.Random(SEED)
    conn = open_migrated_index(db)
    try:
        with UnitOfWork(conn) as uow:
            root_id = uow.files.ensure_root(ROOT)
            for index in range(FILES):
                file_record = uow.files.add(
                    root_id,
                    FileRecord(
                        path=ROOT / f"d_{index:04d}.pdf",
                        size=4096,
                        mtime_ns=MTIME_NS,
                        kind=FileKind.PDF,
                        state=FileState.COMPLETE,
                        hash=f"page-hash-{index}",
                    ),
                )
                if file_record.id is None:
                    raise AssertionError("the file row has no id")
                pages = pools[rng.randrange(len(pools))]
                uow.pages.replace_pages(file_record.id, pages)
    finally:
        conn.close()


def test_field_pass_speed_and_memory_for_500_files(tmp_path: Path) -> None:
    pools = _tuning_pages(tmp_path / "tuning")
    db = tmp_path / "fields.db"
    _field_pass_index(db, pools)
    readers = DocumentReaderRegistry((ContractReader(), InvoiceReader()))
    field_pass = FieldPass(lambda: open_migrated_index(db), readers, rules_version=RULES_VERSION)
    with PeakRss() as sampler:
        started = perf_counter()
        counts = field_pass.run()
        seconds = perf_counter() - started
    ms_per_file = seconds * 1000 / FILES
    print(
        f"\nFIELD PASS files={FILES} read={counts.read} records={counts.records} "
        f"failed={counts.failed} ms_per_file={ms_per_file:.1f} "
        f"peak_mib={sampler.peak / 1024**2:.0f}"
    )
    assert counts.read == FILES
    assert counts.failed == 0
    assert sampler.peak < PEAK_LIMIT_BYTES
