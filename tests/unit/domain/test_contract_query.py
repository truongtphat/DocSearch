"""The contract query checks its own rules before any layer uses it (M15-T09).

Every refused combination must raise ``ValueError`` with a plain reason, and the amount limits
must be the ones the index uses (``MAX_ABS_AMOUNT`` is shared with ``index/field_rows``).
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from docsearch.domain.contract_query import MAX_LIMIT, ContractQuery
from docsearch.domain.document_lists import MAX_ABS_AMOUNT, ListSort
from docsearch.index.field_rows import to_minor_checked

DAY = date(2025, 1, 1)
LATER = date(2025, 6, 1)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"date_from": DAY, "date_to": DAY},
        {"end_from": DAY, "end_to": LATER},
        {"value_min": Decimal("1"), "value_max": Decimal("1")},
        {"value_min": Decimal("999999999999999.99")},
        {"value_max": Decimal("-999999999999999.99")},
        {"value_min": Decimal("0.01"), "value_max": Decimal("0.02")},
        {"limit": 1},
        {"limit": MAX_LIMIT, "offset": 0},
        {"offset": 10**6, "limit": 5},
        {"sort": ListSort.END_ASC, "needs_checking": True},
    ],
)
def test_accepted_queries(kwargs: dict[str, Any]) -> None:
    query = ContractQuery(**kwargs)
    assert isinstance(query, ContractQuery)


@pytest.mark.parametrize(
    ("kwargs", "reason"),
    [
        ({"date_from": LATER, "date_to": DAY}, "signing date from is after signing date to"),
        ({"end_from": LATER, "end_to": DAY}, "end date from is after end date to"),
        ({"value_min": Decimal("5"), "value_max": Decimal("4")}, "value min is above value max"),
        ({"value_min": Decimal("NaN")}, "amounts must be finite numbers"),
        ({"value_max": Decimal("Infinity")}, "amounts must be finite numbers"),
        ({"value_min": MAX_ABS_AMOUNT}, "amounts must be below 10**15"),
        ({"value_max": -MAX_ABS_AMOUNT}, "amounts must be below 10**15"),
        ({"value_min": Decimal("1.005")}, "amounts must have at most two decimal places"),
        ({"value_max": Decimal("0.001")}, "amounts must have at most two decimal places"),
        ({"limit": 0}, "limit must be between 1 and 1000"),
        ({"limit": MAX_LIMIT + 1}, "limit must be between 1 and 1000"),
        ({"offset": -1}, "offset must not be negative"),
    ],
)
def test_refused_queries_give_a_plain_reason(kwargs: dict[str, Any], reason: str) -> None:
    with pytest.raises(ValueError, match=re.escape(reason)):
        ContractQuery(**kwargs)


def test_amount_limit_is_the_index_limit() -> None:
    assert Decimal(10) ** 15 == MAX_ABS_AMOUNT
    assert to_minor_checked(MAX_ABS_AMOUNT - Decimal("0.01")) > 0
    with pytest.raises(ValueError, match="out of range"):
        to_minor_checked(MAX_ABS_AMOUNT)
