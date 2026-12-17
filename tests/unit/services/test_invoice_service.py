"""Service tests for the invoice list, totals, detail and paths (M13-T08).

The index is built once per module from the synthetic e-invoice set (T02). Every expectation is
computed from the sidecar truth files or from plain Python on them, never from the code under
test. Filters, sorts and paging are checked on the twenty-two good and broken invoices. The
broken invoices share their serial and number with a good one, so invoices are matched by
their stored id, found through the file path.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.domain.invoice import CurrencyTotals, EInvoice, InvoiceSort
from docsearch.domain.invoice_query import InvoicePage, InvoiceQuery
from docsearch.domain.search_spec import Period
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch.index.unit_of_work import UnitOfWork
from docsearch.services.indexing import IndexingService
from docsearch.services.invoices import InvoiceService
from docsearch.text.languages import builtin_packs
from docsearch.text.normalize import Normalizer
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth

PINNED_TODAY = date(2025, 3, 15)
ALL = InvoiceQuery(limit=1000)


@dataclass(frozen=True, slots=True)
class Truth:
    """One good or broken invoice: its stored id, its file and what the truth file says."""

    invoice_id: int
    path: Path
    invoice: EInvoice
    flags: tuple[str, ...]
    group: str


def _plain(text: str) -> str:
    """Lower case without accents, written here independently of the search fold."""
    spaced = text.replace("đ", "d").replace("Đ", "D")
    decomposed = unicodedata.normalize("NFD", spaced)
    return "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn").casefold()


def _compact(value: str | None) -> str:
    return "".join((value or "").split())


def _sum(values: Iterable[Decimal | None]) -> Decimal:
    return sum((value for value in values if value is not None), Decimal(0))


def _service(db: Path, today: date = PINNED_TODAY) -> InvoiceService:
    return InvoiceService(
        lambda: open_migrated_index(db), today=lambda: today, index_exists=lambda: True
    )


def _matching(service: InvoiceService, query: InvoiceQuery) -> set[int]:
    page = service.list(replace(query, limit=1000))
    assert page.total == len(page.items)
    return {item.id for item in page.items}


def _expected(truth: tuple[Truth, ...], keep: Callable[[EInvoice], bool]) -> set[int]:
    chosen = {item.invoice_id for item in truth if keep(item.invoice)}
    assert chosen, "the filter must match at least one invoice"
    return chosen


def _stored_id(db: Path, path: Path) -> int:
    conn = open_migrated_index(db)
    try:
        uow = UnitOfWork(conn)
        record = uow.files.get_by_path(path)
        assert record is not None and record.id is not None, path.name
        stored = uow.invoices.get_by_file(record.id)
        assert stored is not None, path.name
        return stored.id
    finally:
        conn.close()


@pytest.fixture(scope="module")
def indexed(tmp_path_factory: pytest.TempPathFactory) -> tuple[EInvoiceSet, Path]:
    base = tmp_path_factory.mktemp("invoice_service")
    root = base / "docs"
    db = base / "index.db"
    dataset = generate_einvoices(root, seed=13)
    IndexingService(Settings(roots=(root,)), connect=lambda: open_migrated_index(db)).run(
        RunKind.MANUAL
    )
    return dataset, db


@pytest.fixture(scope="module")
def truth(indexed: tuple[EInvoiceSet, Path]) -> tuple[Truth, ...]:
    dataset, db = indexed
    items: list[Truth] = []
    for item in dataset.files:
        if item.group not in ("good", "broken"):
            continue
        path = dataset.root / item.path
        entry = read_truth(path.with_name(f"{path.name}.truth.json"))
        if entry.invoice is None:
            raise AssertionError(f"no invoice in the truth of {item.path}")
        items.append(
            Truth(
                invoice_id=_stored_id(db, path),
                path=path,
                invoice=entry.invoice,
                flags=entry.expected_flags,
                group=item.group,
            )
        )
    assert len({item.invoice_id for item in items}) == len(items), "one invoice per file"
    return tuple(items)


@pytest.fixture(scope="module")
def service(indexed: tuple[EInvoiceSet, Path]) -> InvoiceService:
    return _service(indexed[1])


def test_unfiltered_list_holds_every_invoice(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    page = service.list(ALL)
    assert page.total == len(truth)
    assert {item.id for item in page.items} == {item.invoice_id for item in truth}


def test_seller_filter_ignores_accents_and_case(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    name = _plain(truth[0].invoice.seller.name)
    got = _matching(service, InvoiceQuery(seller=name.upper()))
    assert got == _expected(truth, lambda inv: name in _plain(inv.seller.name))


def test_buyer_filter_ignores_accents_and_case(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    name = _plain(truth[1].invoice.buyer.name)
    got = _matching(service, InvoiceQuery(buyer=name))
    assert got == _expected(truth, lambda inv: name in _plain(inv.buyer.name))


def test_tax_code_filter_ignores_spaces_on_either_side(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    code = _compact(truth[0].invoice.seller.tax_code)
    got = _matching(service, InvoiceQuery(tax_code=" ".join(code)))
    assert got == _expected(
        truth,
        lambda inv: code in (_compact(inv.seller.tax_code), _compact(inv.buyer.tax_code)),
    )


def test_total_range_is_inclusive_at_both_ends(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    totals = sorted(item.invoice.total for item in truth)
    low, high = totals[2], totals[-3]
    got = _matching(service, InvoiceQuery(total_min=low, total_max=high))
    assert got == _expected(truth, lambda inv: low <= inv.total <= high)
    exact = totals[4]
    got_exact = _matching(service, InvoiceQuery(total_min=exact, total_max=exact))
    assert got_exact == _expected(truth, lambda inv: inv.total == exact)


def test_quick_period_uses_the_injected_today(
    indexed: tuple[EInvoiceSet, Path], truth: tuple[Truth, ...]
) -> None:
    anchor = truth[0].invoice.issue_date
    pinned = _service(indexed[1], today=anchor)
    got_month = _matching(pinned, InvoiceQuery(period=Period.THIS_MONTH))
    assert got_month == _expected(
        truth,
        lambda inv: (inv.issue_date.year, inv.issue_date.month) == (anchor.year, anchor.month),
    )
    got_year = _matching(pinned, InvoiceQuery(period=Period.THIS_YEAR))
    assert got_year == _expected(truth, lambda inv: inv.issue_date.year == anchor.year)


def test_explicit_dates_are_inclusive(service: InvoiceService, truth: tuple[Truth, ...]) -> None:
    dates = sorted(item.invoice.issue_date for item in truth)
    first, last = dates[2], dates[-3]
    got = _matching(service, InvoiceQuery(date_from=first, date_to=last))
    assert got == _expected(truth, lambda inv: first <= inv.issue_date <= last)


def test_flagged_only_is_exactly_the_broken_set(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    broken = {item.invoice_id for item in truth if item.group == "broken"}
    assert {item.invoice_id for item in truth if item.flags} == broken
    assert _matching(service, InvoiceQuery(flagged_only=True)) == broken


def test_currency_filter_ignores_case(service: InvoiceService, truth: tuple[Truth, ...]) -> None:
    got = _matching(service, InvoiceQuery(currency="usd"))
    assert got == _expected(truth, lambda inv: inv.currency == "USD")


@pytest.mark.parametrize(
    ("sort", "reverse"),
    [
        (InvoiceSort.DATE_DESC, True),
        (InvoiceSort.DATE_ASC, False),
    ],
)
def test_date_sorts_match_the_truth(
    service: InvoiceService, truth: tuple[Truth, ...], sort: InvoiceSort, reverse: bool
) -> None:
    items = service.list(replace(ALL, sort=sort)).items
    expected = sorted((item.invoice.issue_date for item in truth), reverse=reverse)
    assert [item.issue_date for item in items] == expected


@pytest.mark.parametrize(
    ("sort", "reverse"),
    [
        (InvoiceSort.TOTAL_DESC, True),
        (InvoiceSort.TOTAL_ASC, False),
    ],
)
def test_total_sorts_match_the_truth(
    service: InvoiceService, truth: tuple[Truth, ...], sort: InvoiceSort, reverse: bool
) -> None:
    items = service.list(replace(ALL, sort=sort)).items
    expected = sorted((item.invoice.total for item in truth), reverse=reverse)
    assert [item.total for item in items] == expected


def test_seller_sort_matches_the_folded_names(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    fold = Normalizer(builtin_packs()).normalize_for_search
    items = service.list(replace(ALL, sort=InvoiceSort.SELLER_ASC)).items
    got = [fold(item.seller_name) for item in items]
    assert got == sorted(fold(item.invoice.seller.name) for item in truth)


def test_paging_visits_every_invoice_once_in_order(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    full = [item.id for item in service.list(ALL).items]
    seen: list[int] = []
    offset = 0
    while True:
        page = service.list(InvoiceQuery(limit=3, offset=offset))
        assert page.total == len(truth)
        assert page.offset == offset
        if not page.items:
            break
        assert len(page.items) <= 3
        seen.extend(item.id for item in page.items)
        offset += 3
    assert seen == full
    assert len(set(seen)) == len(truth)


def test_totals_per_currency_equal_the_truth_sums(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    expected: list[CurrencyTotals] = []
    for currency in sorted({item.invoice.currency for item in truth}):
        group = [item.invoice for item in truth if item.invoice.currency == currency]
        expected.append(
            CurrencyTotals(
                currency=currency,
                count=len(group),
                subtotal=_sum(inv.subtotal for inv in group),
                vat_total=_sum(inv.vat_total for inv in group),
                total=_sum(inv.total for inv in group),
            )
        )
    assert service.totals(InvoiceQuery()) == tuple(expected)


def test_totals_ignore_sort_and_paging(service: InvoiceService) -> None:
    plain = service.totals(InvoiceQuery(currency="USD"))
    paged = service.totals(
        InvoiceQuery(currency="USD", sort=InvoiceSort.SELLER_ASC, limit=1, offset=4)
    )
    assert plain != ()
    assert paged == plain


def test_show_returns_lines_flags_and_paths(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    for item in truth:
        detail = service.show(item.invoice_id)
        assert detail is not None
        assert detail.stored.invoice == item.invoice
        assert tuple(flag.code for flag in detail.stored.flags) == item.flags
        assert detail.xml_path == item.path
        assert detail.pdf_path is not None
        assert detail.pdf_path.name == item.path.name.removesuffix(".xml") + ".pdf"


def test_show_unknown_id_is_none(service: InvoiceService) -> None:
    assert service.show(10**9) is None


def test_show_by_path_is_exact_then_case_insensitive(
    service: InvoiceService, truth: tuple[Truth, ...]
) -> None:
    item = truth[0]
    exact = service.show_by_path(item.path)
    assert exact is not None and exact.stored.invoice == item.invoice
    upper = item.path.with_name(item.path.name.upper())
    folded = service.show_by_path(upper)
    assert folded is not None and folded.stored.invoice == item.invoice
    assert service.show_by_path(item.path.with_name("missing.xml")) is None


@pytest.mark.parametrize(
    "build",
    [
        lambda: InvoiceQuery(period=Period.THIS_MONTH, date_from=date(2025, 1, 1)),
        lambda: InvoiceQuery(period=Period.THIS_YEAR, date_to=date(2025, 1, 1)),
        lambda: InvoiceQuery(date_from=date(2025, 2, 1), date_to=date(2025, 1, 1)),
        lambda: InvoiceQuery(total_min=Decimal("5"), total_max=Decimal("4")),
        lambda: InvoiceQuery(total_min=Decimal("NaN")),
        lambda: InvoiceQuery(total_max=Decimal("Infinity")),
        lambda: InvoiceQuery(limit=0),
        lambda: InvoiceQuery(limit=1001),
        lambda: InvoiceQuery(offset=-1),
    ],
)
def test_invalid_queries_are_refused(build: Callable[[], InvoiceQuery]) -> None:
    with pytest.raises(ValueError):
        build()


def test_no_index_gives_empty_results() -> None:
    def never_connect() -> IndexConnection:
        raise AssertionError("with no index file the service must not connect")

    empty = InvoiceService(never_connect, today=lambda: PINNED_TODAY, index_exists=lambda: False)
    assert empty.list(InvoiceQuery(offset=7)) == InvoicePage((), 0, 7)
    assert empty.totals(InvoiceQuery()) == ()
    assert empty.show(1) is None
    assert empty.show_by_path(Path("missing.xml")) is None
