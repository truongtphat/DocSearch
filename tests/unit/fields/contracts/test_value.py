"""Contract value and currency of the contract reader (M15-T08)."""

from __future__ import annotations

from decimal import Decimal

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.domain.document_lists import CONTRACT_VALUE, CURRENCY
from tests.unit.fields.contracts.support import SALE_HEADER, SALE_PARTIES, by_name, read_fields

NOT_THE_VALUE: tuple[str, ...] = (
    "Tiền đặt cọc: 10.000.000 đồng, bên mua đã nộp trước khi ký.",
    "Tạm ứng lần đầu: 20.000.000 đồng khi ký hợp đồng.",
    "Tiền phạt vi phạm hợp đồng: 5.000.000 đồng mỗi ngày chậm trễ.",
    "Lương cơ bản của người lao động: 8.000.000 đồng mỗi tháng.",
    "Đơn giá sản phẩm: 150.000 đồng cho mỗi mét vuông.",
    "Tổng giá trị gia tăng đã bao gồm: 10.000.000 đồng thuế giá trị gia tăng.",
    "Giới hạn trách nhiệm bồi thường: 50.000.000 đồng.",
    "Thuế giá trị gia tăng 10%: 10.000.000 đồng.",
    "Trong thời gian bảo hành, bên bán chịu 2.000.000 đồng chi phí.",
)


def _with_line(line: str) -> str:
    return "\n".join([*SALE_HEADER, *SALE_PARTIES, "Điều 1. Đối tượng", line])


@pytest.mark.parametrize("line", NOT_THE_VALUE)
def test_deposit_advance_penalty_salary_unit_price_vat_and_limit_are_not_the_value(
    line: str,
) -> None:
    fields = read_fields(_with_line(line))
    assert by_name(fields, CONTRACT_VALUE) is None
    assert by_name(fields, CURRENCY) is None


def test_value_and_currency_after_the_label_are_read_as_written() -> None:
    text = _with_line("Tổng giá trị hợp đồng là 100.000.000 đồng.")
    value = by_name(read_fields(text), CONTRACT_VALUE)
    assert value is not None
    assert value.value == Decimal("100000000")
    assert value.raw == "100.000.000"
    assert value.level is FieldLevel.SURE
    currency = by_name(read_fields(text), CURRENCY)
    assert currency is not None
    assert currency.value == "VND"
    assert currency.raw == "đồng"


def test_two_candidates_with_different_values_give_check_with_competing_values() -> None:
    text = _with_line(
        "Tổng giá trị hợp đồng: 100.000.000 đồng.\nTổng giá trị hợp đồng: 200.000.000 đồng."
    )
    value = by_name(read_fields(text), CONTRACT_VALUE)
    assert value is not None
    assert value.level is FieldLevel.CHECK
    assert "competing_values" in value.reasons


def test_words_and_digits_that_differ_give_check_with_check_failed() -> None:
    text = _with_line("Tổng giá trị hợp đồng là 100.000.000 đồng (Bằng chữ: Hai trăm triệu đồng).")
    value = by_name(read_fields(text), CONTRACT_VALUE)
    assert value is not None
    assert value.level is FieldLevel.CHECK
    assert "check_failed" in value.reasons


def test_words_that_agree_with_the_digits_make_the_value_sure() -> None:
    text = _with_line("Tổng giá trị hợp đồng là 100.000.000 đồng (Bằng chữ: Một trăm triệu đồng).")
    value = by_name(read_fields(text), CONTRACT_VALUE)
    assert value is not None
    assert value.level is FieldLevel.SURE
    assert "cross_checked" in value.reasons


def test_usd_value_and_currency_from_the_words_are_sure() -> None:
    text = _with_line(
        "Giá trị hợp đồng: USD 21,767.00 (Bằng chữ: Hai mươi mốt nghìn bảy trăm sáu mươi "
        "bảy đô la Mỹ)."
    )
    fields = read_fields(text)
    value = by_name(fields, CONTRACT_VALUE)
    currency = by_name(fields, CURRENCY)
    assert value is not None
    assert value.value == Decimal("21767.00")
    assert value.level is FieldLevel.SURE
    assert currency is not None
    assert currency.value == "USD"
    assert currency.raw == "USD"
    assert currency.level is FieldLevel.SURE


def test_currency_is_check_when_the_words_name_another_currency() -> None:
    text = _with_line(
        "Tổng giá trị hợp đồng là 100.000.000 đồng (Bằng chữ: Một trăm triệu đô la Mỹ)."
    )
    currency = by_name(read_fields(text), CURRENCY)
    assert currency is not None
    assert currency.level is FieldLevel.CHECK
    assert "check_failed" in currency.reasons


def test_value_without_a_currency_word_is_check_and_has_no_currency() -> None:
    text = _with_line("Tổng giá trị hợp đồng: 100.000.000.")
    fields = read_fields(text)
    value = by_name(fields, CONTRACT_VALUE)
    assert value is not None
    assert value.level is FieldLevel.CHECK
    assert "no_currency" in value.reasons
    assert by_name(fields, CURRENCY) is None


def test_scan_without_confirmation_never_gives_a_sure_value() -> None:
    text = _with_line("Tổng giá trị hợp đồng là 100.000.000 đồng.")
    fields = read_fields(text, source=RecordSource.SCAN)
    value = by_name(fields, CONTRACT_VALUE)
    assert value is not None
    assert value.level is FieldLevel.CHECK
    assert "unconfirmed_scan" in value.reasons


def test_scan_with_words_that_agree_may_be_sure() -> None:
    text = _with_line("Tổng giá trị hợp đồng là 100.000.000 đồng (Bằng chữ: Một trăm triệu đồng).")
    value = by_name(read_fields(text, source=RecordSource.SCAN), CONTRACT_VALUE)
    assert value is not None
    assert value.level is FieldLevel.SURE


def test_value_span_points_at_the_number_as_written() -> None:
    text = _with_line("Tổng giá trị hợp đồng là 100.000.000 đồng.")
    value = by_name(read_fields(text), CONTRACT_VALUE)
    assert value is not None
    assert value.span is not None
    assert text[value.span.start : value.span.end] == value.raw
