"""Payment passage of the contract reader (M15-T08): as written, under its label or heading."""

from __future__ import annotations

from docsearch.domain.document_fields import FieldLevel
from docsearch.domain.document_lists import PAYMENT_TERMS
from docsearch.fields.contracts.payment import CONFIRM_PAYMENT, LONG_PASSAGE
from tests.unit.fields.contracts.support import SALE_HEADER, SALE_PARTIES, by_name, read_fields

PAYMENT = "Bên mua thanh toán một lần trong vòng 30 ngày kể từ ngày nhận hàng."


def _lines(*lines: str) -> str:
    return "\n".join([*SALE_HEADER, *SALE_PARTIES, *lines])


def test_passage_after_the_label_is_kept_as_written_and_ends_at_the_paragraph() -> None:
    text = _lines(f"Thanh toán: {PAYMENT}", "Thông báo được gửi tới địa chỉ liên lạc.")
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert field.value == PAYMENT
    assert field.level is FieldLevel.CHECK  # another sentence follows: it may belong to it
    assert "open_passage" in field.reasons


def test_a_passage_before_a_new_label_has_no_doubt_but_the_one_of_every_payment() -> None:
    text = _lines(f"Thanh toán: {PAYMENT}", "Bảo hành: theo phụ lục.")
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert (field.value, field.level) == (PAYMENT, FieldLevel.CHECK)
    assert field.reasons == (CONFIRM_PAYMENT,)


def test_an_article_on_price_and_payment_starts_at_its_payment_label() -> None:
    text = _lines(
        "Điều 3. Giá hợp đồng và phương thức thanh toán",
        "3.1. Giá hợp đồng: theo bảng giá.",
        "3.2. Phương thức thanh toán: chuyển khoản.",
        "Thời hạn thanh toán: trong vòng 30 ngày.",
        "Điều 4. Điều khoản chung",
    )
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert field.value == (
        "3.2. Phương thức thanh toán: chuyển khoản. Thời hạn thanh toán: trong vòng 30 ngày."
    )


def test_a_payment_article_that_runs_past_the_page_is_to_check() -> None:
    text = _lines("Điều 3. Phương thức thanh toán", PAYMENT)
    field = by_name(read_fields(text, "Phần tiếp theo của điều này."), PAYMENT_TERMS)
    assert field is not None
    assert field.level is FieldLevel.CHECK


def test_passage_wraps_over_lines_until_its_full_stop() -> None:
    text = _lines(
        "Thanh toán: Bên mua thanh toán một lần trong vòng", "30 ngày kể từ ngày nhận hàng."
    )
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert field.value == "Bên mua thanh toán một lần trong vòng 30 ngày kể từ ngày nhận hàng."
    assert field.raw == "Bên mua thanh toán một lần trong vòng\n30 ngày kể từ ngày nhận hàng."


def test_passage_under_a_payment_heading_runs_to_the_next_article() -> None:
    text = _lines(
        "Điều 3. Phương thức thanh toán",
        PAYMENT,
        "Điều 4. Điều khoản chung",
        "Nội dung khác.",
    )
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert field.value == PAYMENT


def test_label_with_extra_words_before_the_colon_is_a_payment_label() -> None:
    text = _lines("Thanh toán tiền thuê: Tiền thuê được trả đầu mỗi tháng.")
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert field.value == "Tiền thuê được trả đầu mỗi tháng."


def test_passage_longer_than_a_thousand_characters_is_cut_and_checked() -> None:
    long_text = "Bên mua thanh toán theo hợp đồng này " * 40 + "hết."
    field = by_name(read_fields(_lines(f"Thanh toán: {long_text}")), PAYMENT_TERMS)
    assert field is not None
    assert len(str(field.value)) <= 1000
    assert field.level is FieldLevel.CHECK
    assert LONG_PASSAGE in field.reasons


def test_bank_details_alone_are_not_a_payment_passage() -> None:
    text = _lines(
        "Tài khoản số 000-111-222 tại Ngân hàng Demo.", "Ghi chú: liên hệ bộ phận kế toán."
    )
    assert by_name(read_fields(text), PAYMENT_TERMS) is None


def test_payment_passage_on_the_second_page_is_read() -> None:
    first = _lines("Điều 1. Đối tượng")
    second = f"Điều 3. Phương thức thanh toán\n{PAYMENT}\nĐiều 4. Khác"
    field = by_name(read_fields(first, second), PAYMENT_TERMS)
    assert field is not None
    assert field.page == 2
    assert field.value == PAYMENT


def test_payment_span_points_at_the_passage() -> None:
    text = _lines(f"Thanh toán: {PAYMENT}")
    field = by_name(read_fields(text), PAYMENT_TERMS)
    assert field is not None
    assert field.span is not None
    assert text[field.span.start : field.span.end] == field.raw
