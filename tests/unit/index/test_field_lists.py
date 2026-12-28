"""Document lists (M15-T06): filters alone and together, sorts with NULLs last, paging, totals,
refresh after an answer, and query plans that use the indexes.

The corpus is synthetic: fictional parties, invented numbers, and tax codes that fail the checksum.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from docsearch.domain.document_fields import DocumentType, FieldAnswer, FieldLevel, FieldState
from docsearch.domain.document_lists import DocumentCriteria, ListSort
from docsearch.index.unit_of_work import UnitOfWork
from tests.unit.index.field_support import (
    TAX_A,
    TAX_B,
    add_file,
    amount_read,
    answer,
    contract,
    date_read,
    open_index,
    store,
    text_read,
)


@dataclass(frozen=True)
class Spec:
    """One synthetic contract of the corpus."""

    signing: date | None
    end: date | None
    value: Decimal | None
    currency: str | None
    level: FieldLevel
    party: str | None = None
    tax: str | None = None


CORPUS: dict[str, Spec] = {
    "HD-A": Spec(date(2026, 3, 4), date(2027, 3, 4), Decimal("150000000"), "VND",
                 FieldLevel.SURE, "Công ty Sao Mai", TAX_A),
    "HD-B": Spec(date(2026, 1, 10), date(2026, 6, 1), Decimal("2500.50"), "USD",
                 FieldLevel.CHECK, "Công ty Thương Mại Hoa Lan", TAX_B),
    "HD-C": Spec(None, date(2028, 1, 1), Decimal("-100.00"), "USD",
                 FieldLevel.SURE, "Ông Nguyễn Văn Mẫu"),
    "HD-D": Spec(date(2026, 5, 1), None, Decimal("40000"), "VND",
                 FieldLevel.CHECK, "Công ty 100% Mẫu_A", TAX_A),
    "HD-E": Spec(date(2026, 2, 1), None, Decimal("1000"), "VND",
                 FieldLevel.CHECK, "Gạch\\Men"),
    "HD-F": Spec(date(2026, 4, 1), None, Decimal("5000"), "VND", FieldLevel.SURE),
    "HD-G": Spec(date(2025, 12, 1), None, Decimal("300"), None, FieldLevel.CHECK),
}  # fmt: skip


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    db = open_index(tmp_path)
    yield db
    db.close()


def _seed(conn: sqlite3.Connection) -> None:
    """Store the corpus with its answers: D confirmed, E corrected, F rejected."""
    for number, spec in CORPUS.items():
        file_id = add_file(conn, f"Synthetic/{number}.pdf", f"hash-{number}")
        store(conn, file_id, f"hash-{number}", contract(*_reads(number, spec)))
    value_key = ("contract_value", 0)
    answer(conn, "hash-HD-D", value_key, Decimal("40000"), FieldState.CONFIRMED)
    answer(
        conn, "hash-HD-E", value_key, Decimal("1000"), FieldState.CORRECTED, value=Decimal("2000")
    )
    answer(conn, "hash-HD-F", value_key, Decimal("5000"), FieldState.REJECTED)


def _reads(number: str, spec: Spec) -> list[Any]:
    reads: list[Any] = [text_read("contract_number", number)]
    if spec.signing is not None:
        reads.append(date_read("signing_date", spec.signing))
    if spec.end is not None:
        reads.append(date_read("end_date", spec.end))
    if spec.value is not None:
        reads.append(amount_read("contract_value", spec.value, level=spec.level))
    if spec.currency is not None:
        reads.append(text_read("currency", spec.currency))
    if spec.party is not None:
        reads.append(text_read("party_name", spec.party))
    if spec.tax is not None:
        reads.append(text_read("party_tax_code", spec.tax))
    return reads


def _rows(conn: sqlite3.Connection, criteria: DocumentCriteria, sort: ListSort) -> list[Any]:
    return list(UnitOfWork(conn).fields.list_page(criteria, sort, 100, 0))


def _numbers(conn: sqlite3.Connection, criteria: DocumentCriteria, sort: ListSort) -> list[str]:
    return [str(row.number) for row in _rows(conn, criteria, sort)]


def _filtered(conn: sqlite3.Connection, filters: Mapping[str, Any]) -> set[str]:
    return set(_numbers(conn, DocumentCriteria(**filters), ListSort.DATE_ASC))


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"party": "sao mai"}, {"HD-A"}),
        ({"party": "HOA LAN"}, {"HD-B"}),
        ({"party": "100%"}, {"HD-D"}),
        ({"party": "_a"}, {"HD-D"}),
        ({"party": "\\"}, {"HD-E"}),
        ({"tax_code": TAX_A}, {"HD-A", "HD-D"}),
        ({"tax_code": "3333 333 333"}, {"HD-B"}),
        ({"date_from": date(2026, 3, 1)}, {"HD-A", "HD-F", "HD-D"}),
        ({"date_to": date(2026, 2, 28)}, {"HD-B", "HD-E", "HD-G"}),
        ({"end_from": date(2027, 1, 1), "end_to": date(2027, 12, 31)}, {"HD-A"}),
        ({"value_min": Decimal("1000"), "value_max": Decimal("1000000")}, {"HD-B", "HD-D", "HD-E"}),
        ({"currency": "usd"}, {"HD-B", "HD-C"}),
        ({"needs_checking": True}, {"HD-B", "HD-G"}),
    ],
)
def test_each_filter_alone(
    conn: sqlite3.Connection, filters: Mapping[str, Any], expected: set[str]
) -> None:
    _seed(conn)
    assert _filtered(conn, filters) == expected


@pytest.mark.parametrize(
    ("filters", "expected"),
    [
        ({"currency": "USD", "value_min": Decimal("0")}, {"HD-B"}),
        ({"party": "sao mai", "tax_code": TAX_B}, set()),
        ({"party": "100%", "tax_code": TAX_A}, {"HD-D"}),
        ({"date_from": date(2026, 3, 1), "currency": "VND"}, {"HD-A", "HD-F", "HD-D"}),
    ],
)
def test_filters_together(
    conn: sqlite3.Connection, filters: Mapping[str, Any], expected: set[str]
) -> None:
    _seed(conn)
    assert _filtered(conn, filters) == expected


def test_name_and_tax_must_match_the_same_party(conn: sqlite3.Connection) -> None:
    _seed(conn)
    # "Hoa Lan" is the party of HD-B, and TAX_A is the tax code of HD-A and HD-D only.
    assert _filtered(conn, {"party": "hoa lan", "tax_code": TAX_A}) == set()


def test_a_contract_with_two_matching_parties_is_listed_and_counted_once(
    conn: sqlite3.Connection,
) -> None:
    _seed(conn)
    file_id = add_file(conn, "Synthetic/HD-M.pdf", "hash-HD-M")
    store(
        conn,
        file_id,
        "hash-HD-M",
        contract(
            text_read("contract_number", "HD-M"),
            amount_read("contract_value", Decimal("700")),
            text_read("currency", "VND"),
            text_read("party_name", "Công ty Bạch Tuyết", index=0),
            text_read("party_tax_code", TAX_A, index=0),
            text_read("party_name", "Công ty Sông Hồng", index=1),
            text_read("party_tax_code", TAX_B, index=1),
        ),
    )
    repo = UnitOfWork(conn).fields
    # The name of party 0 and the name of party 1 each list the contract, once.
    assert _filtered(conn, {"party": "bach tuyet"}) == {"HD-M"}
    assert _filtered(conn, {"party": "song hong"}) == {"HD-M"}
    assert _filtered(conn, {"party": "song hong", "tax_code": TAX_B}) == {"HD-M"}
    # Party 1 has the name, party 0 the tax code: not the same party, so not listed.
    assert _filtered(conn, {"party": "song hong", "tax_code": TAX_A}) == set()
    criteria = DocumentCriteria(party="song hong")
    assert repo.count(criteria) == 1
    vnd = {item.currency: item for item in repo.totals(criteria)}["VND"]
    assert (vnd.count, vnd.total) == (1, Decimal("700"))


def test_sorts_put_nulls_last_and_break_ties_by_id(conn: sqlite3.Connection) -> None:
    _seed(conn)
    everything = DocumentCriteria()
    assert _numbers(conn, everything, ListSort.DATE_DESC) == [
        "HD-D", "HD-F", "HD-A", "HD-E", "HD-B", "HD-G", "HD-C",
    ]  # fmt: skip
    assert _numbers(conn, everything, ListSort.DATE_ASC) == [
        "HD-G", "HD-B", "HD-E", "HD-A", "HD-F", "HD-D", "HD-C",
    ]  # fmt: skip
    assert _numbers(conn, everything, ListSort.VALUE_DESC) == [
        "HD-A", "HD-D", "HD-B", "HD-E", "HD-G", "HD-C", "HD-F",
    ]  # fmt: skip
    assert _numbers(conn, everything, ListSort.VALUE_ASC) == [
        "HD-C", "HD-G", "HD-E", "HD-B", "HD-D", "HD-A", "HD-F",
    ]  # fmt: skip
    assert _numbers(conn, everything, ListSort.END_ASC) == [
        "HD-B", "HD-A", "HD-C", "HD-D", "HD-E", "HD-F", "HD-G",
    ]  # fmt: skip
    assert UnitOfWork(conn).fields.count(everything) == len(CORPUS)


def test_paging_has_no_overlap_and_covers_the_list(conn: sqlite3.Connection) -> None:
    _seed(conn)
    repo = UnitOfWork(conn).fields
    pages = [
        [str(row.number) for row in repo.list_page(DocumentCriteria(), ListSort.DATE_DESC, 2, at)]
        for at in (0, 2, 4, 6)
    ]
    flat = [number for page in pages for number in page]
    assert flat == _numbers(conn, DocumentCriteria(), ListSort.DATE_DESC)
    assert len(set(flat)) == len(CORPUS)


def test_summary_shows_effective_values_and_check_counts(conn: sqlite3.Connection) -> None:
    _seed(conn)
    rows = {str(row.number): row for row in _rows(conn, DocumentCriteria(), ListSort.DATE_ASC)}
    shown = [(n, rows[n].value, rows[n].value_settled, rows[n].check_count) for n in rows]
    assert ("HD-E", Decimal("2000"), True, 0) in shown
    assert ("HD-F", None, False, 0) in shown
    assert ("HD-B", Decimal("2500.50"), False, 1) in shown
    assert ("HD-D", Decimal("40000"), True, 0) in shown


def test_totals_count_only_settled_values_per_currency(conn: sqlite3.Connection) -> None:
    _seed(conn)
    totals = {item.currency: item for item in UnitOfWork(conn).fields.totals(DocumentCriteria())}
    assert set(totals) == {"USD", "VND"}
    # VND: A (sure), D (confirmed), E (corrected to 2000); F is rejected and counts nowhere.
    vnd = totals["VND"]
    assert (vnd.count, vnd.total, vnd.to_check) == (3, Decimal("150042000"), 0)
    # USD: C settled; B waits to be checked; G has no currency and counts nowhere.
    usd = totals["USD"]
    assert (usd.count, usd.total, usd.to_check) == (1, Decimal("-100.00"), 1)


def test_refresh_changes_list_totals_and_party_filter(conn: sqlite3.Connection) -> None:
    _seed(conn)
    assert _filtered(conn, {"party": "100%"}) == {"HD-D"}
    answer(conn, "hash-HD-B", ("contract_value", 0), Decimal("2500.50"), FieldState.CONFIRMED)
    answer(conn, "hash-HD-D", ("party_name", 0), "Công ty 100% Mẫu_A", FieldState.REJECTED)
    repo = UnitOfWork(conn).fields
    usd = {item.currency: item for item in repo.totals(DocumentCriteria())}["USD"]
    assert (usd.count, usd.total, usd.to_check) == (2, Decimal("2400.50"), 0)
    assert _filtered(conn, {"party": "100%"}) == set()
    checks = {
        str(row.number): row.check_count
        for row in _rows(conn, DocumentCriteria(), ListSort.DATE_ASC)
    }
    assert checks["HD-B"] == 0


def test_refresh_reports_how_many_records_changed(conn: sqlite3.Connection) -> None:
    _seed(conn)
    rejected = FieldAnswer(FieldState.REJECTED, datetime(2026, 1, 1, tzinfo=UTC))
    with UnitOfWork(conn) as uow:
        uow.field_answers.put(
            "hash-HD-B", DocumentType.CONTRACT, ("contract_value", 0), Decimal("2500.50"), rejected
        )
        assert uow.fields.refresh("hash-HD-B") == 1
        assert uow.fields.refresh("hash-HD-B") == 0


def _bulk(
    conn: sqlite3.Connection, count: int
) -> None:  # many contracts: realistic counts for ANALYZE
    for index in range(count):
        number = f"BULK-{index}"
        file_id = add_file(conn, f"Synthetic/bulk-{index}.pdf", f"hash-{number}")
        reads = [
            text_read("contract_number", number),
            date_read("signing_date", date(2026, 1, 1) + timedelta(days=index)),
            amount_read("contract_value", Decimal(1000 + index)),
            text_read("currency", "VND"),
            text_read("party_name", f"Đơn vị {index}"),
            text_read("party_tax_code", f"{9900000000 + index}"),
        ]
        store(conn, file_id, f"hash-{number}", contract(*reads))
    conn.execute("ANALYZE")


def _plan_of(conn: sqlite3.Connection, call: Callable[[], object], prefix: str) -> str:
    """The query plan of the first statement that ``call`` runs and that starts with ``prefix``."""
    statements: list[str] = []
    conn.set_trace_callback(statements.append)
    try:
        call()
    finally:
        conn.set_trace_callback(None)
    sql = next(text for text in statements if text.startswith(prefix))
    rows = conn.execute(f"EXPLAIN QUERY PLAN {sql}").fetchall()
    return " | ".join(str(row[3]) for row in rows)


def test_query_plans_use_the_indexes(conn: sqlite3.Connection) -> None:
    _bulk(conn, 150)
    repo = UnitOfWork(conn).fields
    lists = "SELECT r.id"
    everything = DocumentCriteria()
    desc = _plan_of(conn, lambda: repo.list_page(everything, ListSort.DATE_DESC, 10, 0), lists)
    asc = _plan_of(conn, lambda: repo.list_page(everything, ListSort.DATE_ASC, 10, 0), lists)
    ending = DocumentCriteria(end_from=date(2027, 1, 1))
    end = _plan_of(conn, lambda: repo.list_page(ending, ListSort.END_ASC, 10, 0), lists)
    tax = _plan_of(
        conn, lambda: repo.count(DocumentCriteria(tax_code="9900000007")), "SELECT COUNT"
    )
    unread = _plan_of(conn, lambda: repo.unread(1, 10), "SELECT f.id")
    assert "document_records_date (" in desc, desc
    assert "document_records_date_asc" in asc, asc
    assert "document_records_end" in end, end
    assert "document_parties_tax" in tax, tax
    assert "SCAN" not in unread and "SEARCH f USING INTEGER PRIMARY KEY" in unread, unread
