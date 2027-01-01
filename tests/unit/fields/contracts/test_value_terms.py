"""Value and currency on forms the testkit does not hold (M15-T47, step 2).

Usual forms give the amount as written with its currency; near misses give no value or a value to
check. Fictional forms only, written for these rules.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.domain.document_lists import CONTRACT_VALUE, CURRENCY
from tests.unit.fields.contracts.support import by_name, read_fields
from tests.unit.fields.contracts.terms_support import (
    CHECK,
    SURE,
    article,
    contract_with,
    field_of,
    is_no_value_or_check,
)

# ---------------------------------------------------------------- step 2: value and currency

VALUE_USUAL: list[tuple[str, str, Decimal, str]] = [
    ("appendix value", "Giá trị phụ lục: 12.500.000 đồng.", Decimal("12500000"), "VND"),
    (
        "total with tax in a table",
        "Tổng cộng đã gồm thuế: 45.000.000 đồng.",
        Decimal("45000000"),
        "VND",
    ),
    ("total after tax", "Tổng giá trị sau thuế: 22.000.000 đồng.", Decimal("22000000"), "VND"),
    ("payment total", "Tổng thanh toán: 8.800.000 đồng.", Decimal("8800000"), "VND"),
    (
        "all-in freight",
        "Cước vận chuyển trọn gói là 15.000.000 đồng.",
        Decimal("15000000"),
        "VND",
    ),
    ("loan amount", "Số tiền cho vay: 300.000.000 đồng.", Decimal("300000000"), "VND"),
    ("consulting fee", "Phí tư vấn: 25.000.000 VND.", Decimal("25000000"), "VND"),
    ("job value", "Giá trị khoán: 18.000.000 đồng.", Decimal("18000000"), "VND"),
    (
        "value with tax inside the brackets",
        "Giá trị hợp đồng đã gồm thuế: 110.000.000 đồng.",
        Decimal("110000000"),
        "VND",
    ),
    (
        "all-in price in dollars",
        "Giá trọn gói: 50,000,000 USD.",
        Decimal("50000000"),
        "USD",
    ),
    (
        "total after tax of the contract",
        "Tổng giá trị hợp đồng sau thuế: 33.000.000 đồng.",
        Decimal("33000000"),
        "VND",
    ),
    (
        "all-in value with the words that agree",
        "Giá trị phần việc: 90.000.000 đồng (Bằng chữ: Chín mươi triệu đồng).",
        Decimal("90000000"),
        "VND",
    ),
    (
        "value in a table with VAT before it",
        "Tiền hàng chưa có thuế: 40.909.091 đồng.\n"
        "Thuế giá trị gia tăng (10%): 4.090.909 đồng.\n"
        "Tổng cộng đã gồm thuế: 45.000.000 đồng.",
        Decimal("45000000"),
        "VND",
    ),
]

VALUE_NEAR_MISSES: list[tuple[str, str]] = [
    ("unit price", "Đơn giá: 500.000 đồng/kg."),
    ("value before tax", "Tổng cộng: 40.909.091 đồng (chưa thuế)."),
    ("VAT alone", "Thuế giá trị gia tăng: 4.090.909 đồng."),
    ("sum before tax with a label", "Giá trị hợp đồng chưa gồm thuế: 40.000.000 đồng."),
    ("price per order", "Giá trị hợp đồng theo từng đơn hàng: 5.000.000 đồng."),
    ("monthly instalment", "Tiền trả góp hằng tháng: 5.000.000 đồng."),
    ("limit of liability", "Giá trị hợp đồng, giới hạn bồi thường: 20.000.000 đồng."),
    ("deposit as a value", "Tiền đặt cọc: 5.000.000 đồng."),
]


@pytest.mark.parametrize(
    ("form", "line", "amount", "code"), VALUE_USUAL, ids=[item[0] for item in VALUE_USUAL]
)
def test_usual_value_form_is_read_and_its_currency_follows(
    form: str, line: str, amount: Decimal, code: str
) -> None:
    fields = read_fields(contract_with(*article("Điều 2. Giá trị hợp đồng", line)))
    value = by_name(fields, CONTRACT_VALUE)
    currency = by_name(fields, CURRENCY)
    assert value is not None, form
    assert (value.value, value.level) == (amount, SURE), form
    assert currency is not None, form
    assert (currency.value, currency.level) == (code, SURE), form


@pytest.mark.parametrize(
    ("form", "line"), VALUE_NEAR_MISSES, ids=[item[0] for item in VALUE_NEAR_MISSES]
)
def test_near_miss_gives_no_contract_value(form: str, line: str) -> None:
    value = field_of(CONTRACT_VALUE, *article("Điều 2. Giá trị hợp đồng", line))
    assert is_no_value_or_check(value), form


def test_amount_in_words_that_differs_makes_the_value_check() -> None:
    value = field_of(
        CONTRACT_VALUE,
        *article(
            "Điều 2. Giá trị hợp đồng",
            "Giá trị phụ lục: 12.500.000 đồng (Bằng chữ: Mười triệu đồng).",
        ),
    )
    assert value is not None
    assert value.level is CHECK


def test_two_different_candidates_make_the_value_check() -> None:
    value = field_of(
        CONTRACT_VALUE,
        *article(
            "Điều 2. Giá trị hợp đồng",
            "Giá trị hợp đồng: 100.000.000 đồng.",
            "Giá trị phụ lục: 20.000.000 đồng.",
        ),
    )
    assert value is not None
    assert value.level is CHECK
