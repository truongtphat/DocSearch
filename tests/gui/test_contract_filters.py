"""The contract filters (M15-T11): typed values, the checks, and the query they make.

The rules are those of the ``contracts`` CLI (a plain decimal, a real day, a query that checks its
own rules). Values are fictional; no document is read.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from docsearch.domain.contract_query import ContractQuery
from docsearch.domain.document_lists import ListSort
from docsearch.gui.viewmodels import invoice_filters, typed_filters
from docsearch.gui.viewmodels.contract_filters import (
    ERROR_AMOUNT,
    ERROR_DATE,
    ERROR_RANGE,
    ContractFilterState,
    query_of,
)
from docsearch.gui.viewmodels.typed_filters import (
    FilterRefusedError,
    amount_or_none,
    day_or_none,
    text_or_none,
)

PAGE = 25


def test_the_empty_state_is_the_unfiltered_first_page() -> None:
    assert query_of(ContractFilterState(), PAGE) == ContractQuery(limit=PAGE)


def test_empty_and_blank_texts_mean_no_filter() -> None:
    query = query_of(ContractFilterState(party="   ", tax_code="", currency="  "), PAGE)
    assert (query.party, query.tax_code, query.currency) == (None, None, None)


def test_texts_are_stripped_and_the_currency_is_kept_as_typed() -> None:
    query = query_of(ContractFilterState(party=" Beta Co ", currency=" usd"), PAGE)
    assert query.party == "Beta Co"
    assert query.currency == "usd"


@pytest.mark.parametrize(
    ("state", "field", "expected"),
    [
        (ContractFilterState(value_min="1000"), "value_min", Decimal("1000")),
        (ContractFilterState(value_max="2000.50"), "value_max", Decimal("2000.50")),
        (ContractFilterState(date_from="2026-01-01"), "date_from", date(2026, 1, 1)),
        (ContractFilterState(date_to="2026-02-28"), "date_to", date(2026, 2, 28)),
        (ContractFilterState(end_from="2027-03-01"), "end_from", date(2027, 3, 1)),
        (ContractFilterState(end_to="2027-12-31"), "end_to", date(2027, 12, 31)),
        (ContractFilterState(needs_checking=True), "needs_checking", True),
        (ContractFilterState(sort=ListSort.END_ASC), "sort", ListSort.END_ASC),
    ],
)
def test_each_filter_reaches_its_query_field(
    state: ContractFilterState, field: str, expected: object
) -> None:
    assert getattr(query_of(state, PAGE), field) == expected


@pytest.mark.parametrize("text", ["1e3", "1,000", "ten", "-"])
def test_an_amount_that_is_not_a_plain_decimal_is_refused(text: str) -> None:
    with pytest.raises(FilterRefusedError) as caught:
        query_of(ContractFilterState(value_min=text), PAGE)
    assert caught.value.key == ERROR_AMOUNT


@pytest.mark.parametrize("text", ["2026-1-01", "04/03/2026", "2026-02-30", "soon"])
def test_a_day_that_is_not_a_real_iso_day_is_refused(text: str) -> None:
    with pytest.raises(FilterRefusedError) as caught:
        query_of(ContractFilterState(end_from=text), PAGE)
    assert caught.value.key == ERROR_DATE


def test_a_range_that_is_upside_down_is_refused_with_its_own_key() -> None:
    state = ContractFilterState(date_from="2026-03-01", date_to="2026-02-01")
    with pytest.raises(FilterRefusedError) as caught:
        query_of(state, PAGE)
    assert caught.value.key == ERROR_RANGE


def test_an_amount_of_ten_to_the_fifteenth_is_refused_by_the_query() -> None:
    with pytest.raises(FilterRefusedError) as caught:
        query_of(ContractFilterState(value_max="1000000000000000"), PAGE)
    assert caught.value.key == ERROR_RANGE


def test_the_typed_value_checks_return_none_for_empty_text() -> None:
    assert text_or_none("  ") is None
    assert amount_or_none("", ERROR_AMOUNT) is None
    assert day_or_none(" ", ERROR_DATE) is None


def test_the_typed_value_checks_refuse_with_the_given_key() -> None:
    with pytest.raises(FilterRefusedError) as amount:
        amount_or_none("x", "some.amount")
    assert amount.value.key == "some.amount"
    with pytest.raises(FilterRefusedError) as day:
        day_or_none("x", "some.day")
    assert day.value.key == "some.day"


def test_the_invoice_filters_share_the_same_refusal_class() -> None:
    assert invoice_filters.FilterRefusedError is typed_filters.FilterRefusedError
