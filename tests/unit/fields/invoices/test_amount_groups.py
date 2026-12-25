"""Cause D of M15-T30: amounts grouped by spaces ("8 856 000", "10 329 000 đ").

Groups join only inside one cell with a normal space between them; the first group has 1 to 3
digits and every other group exactly 3. Two numbers of neighbouring columns are not one amount,
and a phone or an account number is never an amount.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.domain.preview import WordBox
from docsearch.fields.invoices.amounts import MARKER_REPAIRED, amount_of, amount_tokens
from docsearch.fields.invoices.dong_code import is_ocr_dong
from tests.unit.fields.invoices.page_builder import Row, document_of, fields_of

TITLE: Row = [("HÓA ĐƠN GIÁ TRỊ GIA TĂNG", 150)]
ITEMS: tuple[Row, ...] = (
    [("STT Tên hàng hóa, dịch vụ", 50), ("Thành tiền", 400)],
    [("1 Hàng hóa mẫu", 50), ("100 000", 400)],
)


def _totals(subtotal: str, vat: str, total: str) -> dict[str, object]:
    rows: list[Row] = [
        TITLE,
        *ITEMS,
        [("Cộng tiền hàng", 56), (subtotal, 420)],
        [("Tiền thuế GTGT", 56), (vat, 420)],
        [("Tổng cộng tiền thanh toán", 56), (total, 420)],
    ]
    fields = fields_of(document_of(rows))
    return {name: item.value for name, item in fields.items()}


def test_space_grouped_amounts_are_read_as_one_amount() -> None:
    values = _totals("9 390 000", "939 000", "10 329 000")
    assert values["subtotal"] == Decimal("9390000")
    assert values["vat_total"] == Decimal("939000")
    assert values["total"] == Decimal("10329000")


def test_space_grouped_amount_with_a_currency_mark_is_read() -> None:
    values = _totals("1 000 000", "100 000", "1 100 000 đ")
    assert values["total"] == Decimal("1100000")


def test_two_digit_group_inside_an_amount_cell_is_no_amount() -> None:
    values = _totals("14 67 000", "939 000", "10 329 000")
    assert "subtotal" not in values


@pytest.mark.parametrize("text", ["0912 345 678", "102 456 789 012"])
def test_phone_or_account_number_under_a_total_label_is_no_amount(text: str) -> None:
    values = _totals(text, "939 000", "10 329 000")
    assert "subtotal" not in values


def test_groups_of_neighbouring_columns_are_not_one_amount() -> None:
    rows: list[Row] = [
        TITLE,
        *ITEMS,
        [("Tổng cộng tiền thanh toán", 56), ("14", 420), ("67 000", 470)],
    ]
    fields = fields_of(document_of(rows))
    assert "total" not in fields


def _box(text: str, x0: float, x1: float) -> WordBox:
    """A word of one line, 10 points high (one word height is 10 points)."""
    return WordBox(text=text, x0=x0, y0=0.0, x1=x1, y1=10.0)


def test_scan_gap_of_six_tenths_joins_the_digit_groups() -> None:
    words = [_box("8", 0, 5), _box("856", 5 + 6, 20 + 6), _box("000", 26 + 6, 41 + 6)]
    tokens = amount_tokens(tuple(words), 10.0)
    assert [amount.value for _taken, amount in tokens] == [Decimal("8856000")]


def test_gap_of_a_column_is_not_joined() -> None:
    words = [_box("8", 0, 5), _box("856", 5 + 16, 20 + 16), _box("000", 26 + 16, 41 + 16)]
    values = [amount.value for _taken, amount in amount_tokens(tuple(words), 10.0)]
    assert Decimal("8856000") not in values


def test_ocr_misread_dong_code_after_an_amount_is_a_repaired_marker() -> None:
    amount = amount_of("10.817.000 VNB")
    assert amount is not None
    assert amount.value == Decimal("10817000")
    assert amount.code == "VND"
    assert amount.doubts == (MARKER_REPAIRED,)


@pytest.mark.parametrize("word", ["USD", "EUR", "GBP"])
def test_known_currency_codes_are_never_repaired(word: str) -> None:
    assert not is_ocr_dong(word)


def test_exact_dong_code_is_no_repair() -> None:
    amount = amount_of("10.817.000 VNĐ")
    assert amount is not None
    assert amount.doubts == ()


def test_scan_split_millions_with_a_comma_group_are_one_amount() -> None:
    # "1 ,913,800" is the VAT of a scan: a first group, then a comma group (M15-T30 fix round).
    words = [_box("19,138,000", 0, 60), _box("1", 70, 75), _box(",913,800", 76, 110)]
    values = [amount.value for _taken, amount in amount_tokens(tuple(words), 10.0)]
    assert values == [Decimal("19138000"), Decimal("1913800")]


def test_ocr_misread_dong_code_on_a_total_keeps_the_value_with_the_repair_doubt() -> None:
    fields = fields_of(document_of(_marked_total("Tổng cộng tiền thanh toán: 110.000 VNB")))
    assert fields["total"].value == Decimal("110000")
    assert "marker_repaired" in fields["total"].reasons


def test_usd_is_never_read_as_a_repaired_dong() -> None:
    fields = fields_of(document_of(_marked_total("Tổng cộng tiền thanh toán: 110.000 USD")))
    assert "marker_repaired" not in fields["total"].reasons


def _marked_total(total: str) -> list[Row]:
    rows: list[Row] = [TITLE, *ITEMS]
    rows.append([("Cộng tiền hàng", 56), ("100 000", 420)])
    rows.append([("Tiền thuế GTGT", 56), ("10 000", 420)])
    rows.append([(total, 56)])
    return rows
