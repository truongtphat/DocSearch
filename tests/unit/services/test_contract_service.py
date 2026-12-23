"""Service tests for the contract list, totals, detail and paths (M15-T09).

The tuning families of the synthetic contract set (T02) are indexed once per module and read by
the field pass (M15-T08). Expectations come from the sidecar truth files and from plain Python on
them, never from the code under test; totals are also checked against the raw rows of the index.
The destructive cases (answers, an invoice-type record, a removed record) run on a copy of the
index file.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from docsearch.domain.contract_query import ContractPage, ContractQuery
from docsearch.domain.document_fields import FieldState
from docsearch.domain.document_lists import DocumentCriteria, DocumentSummary, ListSort
from docsearch.index.db import IndexConnection
from docsearch.index.field_repository import FieldRepository
from docsearch.services.contracts import ContractService
from tests.support.contract_index import (
    KnownContract,
    add_invoice_type_record,
    answer_field,
    check_level_record_ids,
    index_contracts,
    settled_record_ids,
    stored_settled_totals,
    truth_copy_groups,
)
from tests.support.contract_index import plain_form as _plain
from tests.support.invoice_index import Connect, migrated_connector

ALL = ContractQuery(limit=1000)
SORTS = tuple(ListSort)
Key = Callable[[KnownContract], Any]
SORT_KEYS: dict[ListSort, tuple[Key, bool]] = {
    ListSort.DATE_DESC: (lambda item: item.signing_date, True),
    ListSort.DATE_ASC: (lambda item: item.signing_date, False),
    ListSort.VALUE_DESC: (lambda item: item.amount, True),
    ListSort.VALUE_ASC: (lambda item: item.amount, False),
    ListSort.END_ASC: (lambda item: item.end_date, False),
}


@pytest.fixture(scope="module")
def work(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return tmp_path_factory.mktemp("contract_service")


@pytest.fixture(scope="module")
def db(work: Path) -> Path:
    return work / "index.db"


@pytest.fixture(scope="module")
def connect(db: Path) -> Connect:
    return migrated_connector(db)


@pytest.fixture(scope="module")
def known(work: Path, connect: Connect) -> tuple[KnownContract, ...]:
    contracts = index_contracts(work / "docs", connect)
    assert len(contracts) >= 10, "the tuning set has contracts to read"
    return contracts


@pytest.fixture(scope="module")
def service(connect: Connect) -> ContractService:
    return ContractService(connect, index_exists=lambda: True)


@pytest.fixture
def service_on() -> Callable[[Connect], ContractService]:
    """A service factory over any connection factory, with the index file present."""

    def build(connect_to: Connect) -> ContractService:
        return ContractService(connect_to, index_exists=lambda: True)

    return build


@pytest.fixture
def scratch(db: Path, known: tuple[KnownContract, ...], tmp_path: Path) -> Connect:
    """A copy of the indexed set that one test may change."""
    target = tmp_path / "scratch.db"
    shutil.copyfile(db, target)
    return migrated_connector(target)


def _has_party(needle: str) -> Callable[[KnownContract], bool]:
    """The contracts with a party whose search form contains ``needle``."""
    return lambda c: any(needle in _plain(p) for p in c.parties)


def _tax_key(text: str) -> str:
    return "".join(text.split())


def _ids(page: ContractPage) -> list[int]:
    return [row.summary.id for row in page.items]


def _ids_of(known: Iterable[KnownContract]) -> list[int]:
    return sorted(item.record_id for item in known)


def _order(known: tuple[KnownContract, ...], key: Key, descending: bool) -> list[int]:
    """The expected list order: NULLs last; the record id breaks ties in the same direction."""
    present = [item for item in known if key(item) is not None]
    missing = [item for item in known if key(item) is None]
    present.sort(key=lambda item: (key(item), item.record_id), reverse=descending)
    missing.sort(key=lambda item: item.record_id, reverse=descending)
    return [item.record_id for item in present + missing]


def _check_filter(
    service: ContractService,
    known: tuple[KnownContract, ...],
    query: ContractQuery,
    keep: Callable[[KnownContract], bool],
) -> None:
    """The list of ``query`` holds exactly the contracts the truth says it should."""
    page = service.list(query)
    expected = _ids_of(item for item in known if keep(item))
    assert sorted(_ids(page)) == expected
    assert page.total == len(expected)


def test_list_without_filters_shows_every_contract(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    page = service.list(ALL)

    assert page.total == len(known)
    assert sorted(_ids(page)) == _ids_of(known)
    assert page.offset == 0


def test_party_filter_matches_a_part_of_the_name(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    for item in (known[0], known[len(known) // 2]):
        _check_filter(
            service,
            known,
            ContractQuery(party=item.parties[0], limit=1000),
            _has_party(_plain(item.parties[0])),
        )


def test_tax_code_filter_ignores_spaces(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    spaced = next(tax for item in known for tax in item.tax_codes if " " in tax)
    needle = _tax_key(spaced)
    _check_filter(
        service,
        known,
        ContractQuery(tax_code=spaced, limit=1000),
        lambda c: any(_tax_key(t) == needle for t in c.tax_codes),
    )


def test_party_and_tax_code_of_the_same_party_must_match_together(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    owner = next(item for item in known if len(item.party_pairs) >= 2)
    first_name = _plain(owner.party_pairs[0][0])
    second_name, second_tax = owner.party_pairs[1]
    assert second_tax is not None
    wanted_name, wanted_tax = _plain(second_name), _tax_key(second_tax)

    _check_filter(
        service,
        known,
        ContractQuery(party=second_name, tax_code=second_tax, limit=1000),
        lambda c: any(
            wanted_name in _plain(n) and t is not None and _tax_key(t) == wanted_tax
            for n, t in c.party_pairs
        ),
    )
    _check_filter(
        service,
        known,
        ContractQuery(party=owner.party_pairs[0][0], tax_code=second_tax, limit=1000),
        lambda c: any(
            first_name in _plain(n) and t is not None and _tax_key(t) == wanted_tax
            for n, t in c.party_pairs
        ),
    )


def test_signing_date_range_is_inclusive(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    days = sorted(item.signing_date for item in known if item.signing_date is not None)
    low, high = days[len(days) // 4], days[(3 * len(days)) // 4]
    _check_filter(
        service,
        known,
        ContractQuery(date_from=low, limit=1000),
        lambda c: c.signing_date is not None and c.signing_date >= low,
    )
    _check_filter(
        service,
        known,
        ContractQuery(date_to=high, limit=1000),
        lambda c: c.signing_date is not None and c.signing_date <= high,
    )
    _check_filter(
        service,
        known,
        ContractQuery(date_from=low, date_to=high, limit=1000),
        lambda c: c.signing_date is not None and low <= c.signing_date <= high,
    )


def test_end_date_range_is_inclusive(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    ends = sorted(item.end_date for item in known if item.end_date is not None)
    assert ends, "the set has contracts with an end date"
    low, high = ends[0], ends[len(ends) // 2]
    _check_filter(
        service,
        known,
        ContractQuery(end_from=low, end_to=high, limit=1000),
        lambda c: c.end_date is not None and low <= c.end_date <= high,
    )


def test_value_range_is_inclusive(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    amounts = sorted(item.amount for item in known if item.amount is not None)
    low, high = amounts[len(amounts) // 3], amounts[(2 * len(amounts)) // 3]
    _check_filter(
        service,
        known,
        ContractQuery(value_min=low, value_max=high, limit=1000),
        lambda c: c.amount is not None and low <= c.amount <= high,
    )


def test_currency_filter_is_upper_case(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    code = next(item.currency for item in known if item.currency is not None)
    _check_filter(
        service,
        known,
        ContractQuery(currency=code.lower(), limit=1000),
        lambda c: c.currency == code,
    )


def test_two_filters_together_must_both_match(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    item = next(c for c in known if c.amount is not None and c.signing_date is not None)
    assert item.amount is not None and item.signing_date is not None
    needle = _plain(item.parties[0])
    _check_filter(
        service,
        known,
        ContractQuery(party=item.parties[0], currency=item.currency, limit=1000),
        lambda c: any(needle in _plain(p) for p in c.parties) and c.currency == item.currency,
    )
    _check_filter(
        service,
        known,
        ContractQuery(value_min=item.amount, date_from=item.signing_date, limit=1000),
        lambda c: (
            c.amount is not None
            and c.signing_date is not None
            and c.amount >= item.amount
            and c.signing_date >= item.signing_date
        ),
    )


def test_needs_checking_lists_only_contracts_with_a_field_to_check(
    service: ContractService, connect: Connect, known: tuple[KnownContract, ...]
) -> None:
    waiting = check_level_record_ids(connect)
    assert waiting, "the tuning set has a field read at level check"
    _check_filter(
        service,
        known,
        ContractQuery(needs_checking=True, limit=1000),
        lambda c: c.record_id in waiting,
    )


@pytest.mark.parametrize("sort", SORTS, ids=[s.value for s in SORTS])
def test_every_sort_gives_the_expected_order(
    service: ContractService, known: tuple[KnownContract, ...], sort: ListSort
) -> None:
    page = service.list(ContractQuery(sort=sort, limit=1000))

    assert _ids(page) == _order(known, *SORT_KEYS[sort])


@pytest.mark.parametrize("sort", SORTS, ids=[s.value for s in SORTS])
def test_paging_has_no_gap_and_no_repeat(
    service: ContractService, known: tuple[KnownContract, ...], sort: ListSort
) -> None:
    seen: list[int] = []
    offset = 0
    while True:
        page = service.list(ContractQuery(sort=sort, limit=2, offset=offset))
        assert page.total == len(known)
        if not page.items:
            break
        seen.extend(_ids(page))
        offset += len(page.items)
    assert seen == _order(known, *SORT_KEYS[sort])


def _money(item: KnownContract) -> tuple[str, Decimal] | None:
    """The truth currency and amount of a contract; None when the text has one missing."""
    currency, amount = item.currency, item.amount
    return None if currency is None or amount is None else (currency, amount)


def _add(
    expected: dict[str, tuple[int, Decimal, int]],
    currency: str,
    counted: int,
    amount: Decimal,
    waiting: int,
) -> None:
    count, total, to_check = expected.get(currency, (0, Decimal(0), 0))
    expected[currency] = (count + counted, total + amount, to_check + waiting)


def _expected_totals(
    known: tuple[KnownContract, ...], settled: frozenset[int]
) -> dict[str, tuple[int, Decimal, int]]:
    """Per currency from the truth: a contract and its copies count once, at a settled value.

    Which values are settled comes from the stored records (their answers and sure reads); the
    values and the grouping come from the sidecar truth (D-117). A contract with no settled
    copy waits once per currency.
    """
    expected: dict[str, tuple[int, Decimal, int]] = {}
    for members in truth_copy_groups(known):
        money = [(_money(item), item.record_id in settled) for item in members]
        priced = [(pair, flag) for pair, flag in money if pair is not None]
        if not priced:
            continue
        settled_values = {pair for pair, flag in priced if flag}
        for currency, amount in settled_values:
            _add(expected, currency, 1, amount, 0)
        if not settled_values:
            for currency in {pair[0] for pair, _ in priced}:
                _add(expected, currency, 0, Decimal(0), 1)
    return expected


def test_totals_count_each_contract_once_as_the_truth_groups_them(
    service: ContractService, connect: Connect, known: tuple[KnownContract, ...]
) -> None:
    expected = _expected_totals(known, settled_record_ids(connect))
    totals = {line.currency: line for line in service.totals(ALL)}

    assert {cur: (t.count, t.total, t.to_check) for cur, t in totals.items()} == expected
    assert stored_settled_totals(connect) == expected


def test_totals_ignore_sort_and_paging(service: ContractService) -> None:
    paged = service.totals(ContractQuery(limit=1, offset=3, sort=ListSort.END_ASC))

    assert paged == service.totals(ALL)


def test_show_gives_the_row_and_the_fields(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    item = known[0]

    detail = service.show(item.record_id)

    assert detail is not None
    assert detail.path == item.path
    assert detail.row.summary.id == item.record_id
    assert detail.row.parties == item.parties
    assert detail.row.summary.main_date == item.signing_date
    assert detail.row.summary.currency == item.currency
    assert len(detail.stored.record.fields) == len(item.truth.fields)


def test_appendix_number_is_listed(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    appendices = [item for item in known if item.appendix_of is not None]
    assert appendices, "the set has appendices"
    listed = {row.summary.id: row.appendix_of for row in service.list(ALL).items}
    for item in appendices:
        assert listed[item.record_id] == item.appendix_of
        detail = service.show(item.record_id)
        assert detail is not None and detail.row.appendix_of == item.appendix_of


def test_show_by_path_exact_and_in_another_case(
    service: ContractService, known: tuple[KnownContract, ...]
) -> None:
    item = known[1]

    exact = service.show_by_path(item.path)
    other_case = service.show_by_path(Path(str(item.path).upper()))

    assert exact is not None and exact.row.summary.id == item.record_id
    assert other_case is not None and other_case.row.summary.id == item.record_id


def test_unknown_ids_and_paths_give_none(service: ContractService, work: Path) -> None:
    assert service.show(10**9) is None
    assert service.show_by_path(work / "missing.pdf") is None


def test_no_index_file_every_read_is_empty() -> None:
    def refuse() -> IndexConnection:
        raise AssertionError("no connection is opened without an index file")

    empty = ContractService(refuse, index_exists=lambda: False)

    assert empty.list(ALL) == ContractPage((), 0, 0)
    assert empty.totals(ALL) == ()
    assert empty.show(1) is None
    assert empty.show_by_path(Path("missing.pdf")) is None


def test_invoice_type_record_is_not_shown(
    scratch: Connect, service_on: Callable[[Connect], ContractService], work: Path
) -> None:
    service = service_on(scratch)
    before = service.list(ALL)

    record = add_invoice_type_record(scratch, work / "docs")

    after = service.list(ALL)
    assert record not in _ids(after)
    assert after.total == before.total
    assert service.show(record) is None
    assert service.show_by_path(work / "docs" / "invoice_like.pdf") is None


def test_corrected_value_shows_in_list_show_and_totals(
    scratch: Connect,
    service_on: Callable[[Connect], ContractService],
    known: tuple[KnownContract, ...],
) -> None:
    service = service_on(scratch)
    item = next(c for c in known if c.amount is not None)
    corrected = Decimal("1234567.50")

    answer_field(scratch, item, "contract_value", 0, state=FieldState.CORRECTED, value=corrected)

    row = next(r for r in service.list(ALL).items if r.summary.id == item.record_id)
    assert row.summary.value == corrected
    detail = service.show(item.record_id)
    assert detail is not None and detail.row.summary.value == corrected
    found = service.list(ContractQuery(value_min=corrected, value_max=corrected, limit=1000))
    assert item.record_id in _ids(found)
    totals = {line.currency: line for line in service.totals(ALL)}
    for cur, (count, total, waiting) in stored_settled_totals(scratch).items():
        assert (totals[cur].count, totals[cur].total, totals[cur].to_check) == (
            count,
            total,
            waiting,
        )


def test_rejected_party_name_is_left_out(
    scratch: Connect,
    service_on: Callable[[Connect], ContractService],
    known: tuple[KnownContract, ...],
) -> None:
    service = service_on(scratch)
    item = next(c for c in known if len(c.parties) >= 2)
    answer_field(scratch, item, "party_name", 1, state=FieldState.REJECTED)
    expected = tuple(str(f.value) for f in item.fields_named("party_name") if f.index != 1)

    detail = service.show(item.record_id)
    listed = next(r for r in service.list(ALL).items if r.summary.id == item.record_id)

    assert detail is not None and detail.row.parties == expected
    assert listed.parties == expected
    rejected = detail.stored.record.get("party_name", 1)
    assert rejected is not None and rejected.effective is None


def _delete_record(connect: Connect, record_id: int) -> None:
    conn = connect()
    try:
        conn.execute("DELETE FROM document_records WHERE id = ?", (record_id,))
        conn.commit()
    finally:
        conn.close()


def test_record_removed_while_listing_is_left_out(
    scratch: Connect,
    service_on: Callable[[Connect], ContractService],
    known: tuple[KnownContract, ...],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    service = service_on(scratch)
    victim = known[0].record_id
    original = FieldRepository.list_page

    def list_then_remove(
        self: FieldRepository,
        criteria: DocumentCriteria,
        sort: ListSort,
        limit: int,
        offset: int,
    ) -> tuple[DocumentSummary, ...]:
        rows = original(self, criteria, sort, limit, offset)
        _delete_record(scratch, victim)
        return rows

    monkeypatch.setattr(FieldRepository, "list_page", list_then_remove)

    page = service.list(ALL)

    assert victim not in _ids(page)
    assert page.total == len(page.items) == len(known) - 1


def test_rejected_currency_takes_the_value_out_of_the_totals(
    scratch: Connect,
    service_on: Callable[[Connect], ContractService],
    known: tuple[KnownContract, ...],
) -> None:
    service = service_on(scratch)
    item = next(c for c in known if c.amount is not None and c.currency is not None)
    assert item.amount is not None and item.currency is not None
    settled_before = settled_record_ids(scratch)
    detail = service.show(item.record_id)
    assert detail is not None
    copy_ids = {copy.id for copy in detail.copies}
    before = {line.currency: line for line in service.totals(ALL)}[item.currency]

    answer_field(scratch, item, "currency", 0, state=FieldState.REJECTED)

    row = next(r for r in service.list(ALL).items if r.summary.id == item.record_id)
    assert row.summary.value == item.amount
    assert row.summary.currency is None and row.summary.value_settled is False
    assert item.record_id not in settled_record_ids(scratch)
    # A settled copy of the contract still counts it once, so the total only moves when the
    # rejected file was the only settled one of its contract (D-117).
    drops = item.record_id in settled_before and not (copy_ids & settled_before)
    after = {line.currency: line for line in service.totals(ALL)}.get(item.currency)
    after_count = 0 if after is None else after.count
    after_total = Decimal(0) if after is None else after.total
    assert after_count == before.count - (1 if drops else 0)
    assert after_total == before.total - (item.amount if drops else Decimal(0))
