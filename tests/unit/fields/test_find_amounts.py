"""Amount finder: currency forms, separators, OCR repairs, near misses (M15-T05)."""

from __future__ import annotations

import random
from decimal import Decimal

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.fields.base import PageText
from docsearch.fields.certainty import judge
from docsearch.fields.finders import find_amount_in_words, find_amounts
from docsearch.fields.finders.base import (
    AMBIGUOUS_SEPARATOR,
    DIGIT_REPAIRED,
    NO_CURRENCY,
    SPACING_REPAIRED,
    AmountFound,
)


def _all(text: str, labels: tuple[str, ...] = ()) -> tuple[AmountFound, ...]:
    items = find_amounts(PageText(1, text), labels)
    for item in items:
        assert text[item.span.start : item.span.end] == item.raw
    return items


def _one(text: str) -> AmountFound:
    items = _all(text)
    assert len(items) == 1, [item.raw for item in items]
    return items[0]


@pytest.mark.parametrize(
    ("text", "value", "currency"),
    [
        ("Tổng giá trị 1.250.000 đồng.", "1250000", "VND"),
        ("Tổng giá trị 1.250.000 VNĐ.", "1250000", "VND"),
        ("Tổng giá trị VND 1.250.000.", "1250000", "VND"),
        ("Tổng giá trị 1,250,000 VND.", "1250000", "VND"),
        ("Tiền cọc 12,500 VND.", "12500", "VND"),
        ("Giá USD 12,500.00 mỗi tháng.", "12500.00", "USD"),
        ("Giá 12,500.00 USD mỗi tháng.", "12500.00", "USD"),
        ("Giá US$ 12,500.00.", "12500.00", "USD"),
        ("Giá $12,500.00.", "12500.00", "USD"),
        ("Phí € 500.", "500", "EUR"),
        ("Phí EUR 500.50.", "500.50", "EUR"),
        ("Giá 1.250.000đ.", "1250000", "VND"),
    ],
)
def test_currency_forms_read_the_value(text: str, value: str, currency: str) -> None:
    item = _one(text)
    assert item.value == Decimal(value)
    assert item.currency == currency
    assert item.doubts == ()


def test_single_separator_with_three_digits_is_ambiguous_for_other_currencies() -> None:
    assert _one("Giá 12,500 USD.").doubts == (AMBIGUOUS_SEPARATOR,)
    item = _one("Giá 12.500 USD.")
    assert item.value == Decimal("12.500")
    assert item.doubts == (AMBIGUOUS_SEPARATOR,)


def test_single_separator_with_three_digits_is_thousands_for_vnd_without_doubt() -> None:
    item = _one("Tiền cọc 12,500 VND.")
    assert item.value == Decimal(12500)
    assert item.doubts == ()


def test_one_ocr_letter_is_repaired_with_a_doubt_and_raw_is_kept() -> None:
    item = _one("Tổng giá trị 1.25O.000 đồng.")
    assert item.value == Decimal(1250000)
    assert item.raw == "1.25O.000"
    assert item.doubts == (DIGIT_REPAIRED,)
    assert judge(item, source=RecordSource.TEXT, labelled=True, agrees=True)[0] is FieldLevel.CHECK


def test_a_digit_group_broken_by_a_space_is_joined_with_a_doubt() -> None:
    item = _one("Tổng giá trị 1.250. 000 đồng.")
    assert item.value == Decimal(1250000)
    assert item.raw == "1.250. 000"
    assert item.doubts == (SPACING_REPAIRED,)
    assert judge(item, source=RecordSource.TEXT, labelled=True, agrees=True)[0] is FieldLevel.CHECK


def test_two_ocr_letters_give_nothing() -> None:
    assert _all("Tổng giá trị 1.2S0.O00 đồng.") == ()


@pytest.mark.parametrize(
    "text",
    [
        "Tỷ lệ 10% mỗi năm.",
        "Điện thoại 0912.345.678 gọi ngay.",
        "Điều 3 đồng ý.",
        "Thời hạn 12 tháng kể từ ngày ký.",
        "Ngày 05/03/2026 ký kết.",
        "Mã số thuế 0101234567 đồng.",
        "Số lượng 12 chiếc.",
    ],
)
def test_near_misses_are_not_amounts(text: str) -> None:
    assert _all(text) == ()


def test_blanks_in_a_form_give_nothing() -> None:
    assert _all("Tổng giá trị: ........... đồng.") == ()
    assert _all("Giá trị: ...........") == ()


def test_amount_after_a_value_label_has_no_currency_and_a_doubt() -> None:
    items = _all("Giá trị hợp đồng: 2.000.000\n", ("Giá trị hợp đồng",))
    assert [(item.value, item.currency, item.doubts) for item in items] == [
        (Decimal(2000000), "", (NO_CURRENCY,))
    ]


def test_label_followed_by_a_unit_word_is_not_an_amount() -> None:
    assert _all("Giá trị hợp đồng: 15 tháng\n", ("Giá trị hợp đồng",)) == ()


def test_amount_in_words_is_read_over_a_line_break() -> None:
    text = "Tổng: 1.250.000.000 đồng (Bằng chữ: Một tỷ hai trăm năm mươi\ntriệu đồng)."
    items = find_amount_in_words(PageText(1, text))
    assert [(item.value, item.currency) for item in items] == [(Decimal(1250000000), "VND")]
    assert text[items[0].span.start : items[0].span.end] == items[0].raw


def test_amount_in_words_in_dollars() -> None:
    items = find_amount_in_words(PageText(1, "(Bằng chữ: Mười hai nghìn đô la Mỹ)"))
    assert [(item.value, item.currency) for item in items] == [(Decimal(12000), "USD")]


def test_unreadable_words_and_missing_currency_give_nothing() -> None:
    assert find_amount_in_words(PageText(1, "(Bằng chữ: abc xyz đồng)")) == ()
    assert find_amount_in_words(PageText(1, "(Bằng chữ: Mười hai)")) == ()


def test_five_hundred_random_amounts_read_back_exactly() -> None:
    rng = random.Random(15_006)
    for _ in range(500):
        whole = rng.randint(1_000_000, 999_999_999_999)
        if rng.random() < 0.5:
            text = f"{whole:,}".replace(",", ".") + " đồng"
            expected = Decimal(whole)
        else:
            cents = rng.randint(0, 99)
            text = f"USD {whole:,}.{cents:02d}"
            expected = Decimal(f"{whole}.{cents:02d}")
        item = _one(f"Giá {text}.")
        assert item.value == expected, text
        assert item.doubts == (), text


@pytest.mark.parametrize(
    "text",
    [
        "Thời hạn hợp đồng 5 năm kể từ ngày ký.",
        "Hợp đồng 2026 giữa hai bên.",
        "Phụ lục hợp đồng 01 kèm theo.",
        "Căn cứ Hợp đồng 12 đã ký ngày trước.",
        "Trừ theo điểm d 5 ngày làm việc.",
        "Bên B đồng ý với nội dung trên.",
        "Giao 5 đồng hồ treo tường.",
        "Có 2 đồng chủ sở hữu.",
        "Hội đồng 5 thành viên ký.",
        "Cộng đồng 2026 người tham gia.",
        "Bên B đồng thời nhận hàng 10 ngày.",
        "Lao động 1.000 người làm việc.",
        "Chi 1000 dong cho việc khác.",
        "Ký đ 5000 cho việc đó.",
    ],
)
def test_ordinary_words_near_numbers_are_not_money(text: str) -> None:
    assert _all(text) == ()


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("Thanh toán 1.250.000,- đồng.", "1250000"),
        ("Thanh toán 1.250.000.- đồng.", "1250000"),
        ("Thanh toán 1.250.000 (đồng).", "1250000"),
        ("Thanh toán 1.250.000 Việt Nam đồng.", "1250000"),
        ("Thanh toán 1.250.000 đồng Việt Nam.", "1250000"),
        ("Thanh toán 1000 đồng.", "1000"),
        ("Thanh toán 500.000 đồng.", "500000"),
        ("Thanh toán 1.250.000 dong.", "1250000"),
        ("Thanh toán 1.250.000 Đ.", "1250000"),
    ],
)
def test_money_words_after_a_number_read_the_value_as_written(text: str, value: str) -> None:
    item = _one(text)
    assert item.value == Decimal(value)
    assert item.currency == "VND"
    assert item.doubts == ()


def test_dong_without_a_stroke_is_not_read_after_a_plain_number() -> None:
    assert _all("Giá 1000 dong.") == ()


def test_vnd_below_one_thousand_gives_nothing() -> None:
    assert _all("Tiền 500 VND.") == ()
    assert _all("Tiền 999 đồng.") == ()


def test_a_lone_letter_is_never_a_number() -> None:
    assert _all("Mục B đồng.") == ()
