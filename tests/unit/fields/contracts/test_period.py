"""Period fields of the contract reader (M15-T08): start, end and duration as written."""

from __future__ import annotations

from datetime import date

import pytest

from docsearch.domain.document_fields import FieldLevel, RecordSource
from docsearch.domain.document_lists import DURATION, END_DATE, START_DATE
from docsearch.fields.contracts.scan_repair import OCR_LETTER
from tests.unit.fields.contracts.support import SALE_HEADER, SALE_PARTIES, by_name, read_fields


def _with_line(line: str) -> str:
    return "\n".join([*SALE_HEADER, *SALE_PARTIES, "Điều 1. Thời hạn", line])


def test_start_and_end_dates_of_a_period_passage() -> None:
    fields = read_fields(_with_line("Thời hạn hiệu lực: từ ngày 06/03/2026 đến ngày 05/03/2027."))
    start = by_name(fields, START_DATE)
    end = by_name(fields, END_DATE)
    assert start is not None and start.value == date(2026, 3, 6)
    assert end is not None and end.value == date(2027, 3, 5)
    assert start.raw == "06/03/2026"
    assert end.raw == "05/03/2027"
    assert start.level is FieldLevel.SURE


def test_end_date_after_ket_thuc_ngay_is_read() -> None:
    fields = read_fields(_with_line("Thời hạn thuê: từ ngày 01/03/2027, kết thúc ngày 28/02/2032."))
    end = by_name(fields, END_DATE)
    assert end is not None
    assert end.value == date(2032, 2, 28)


@pytest.mark.parametrize(
    "line",
    [
        "Bên mua thanh toán trong vòng 30 ngày kể từ ngày 06/03/2026.",
        "Thanh toán: đợt một ngày 06/03/2026 đến ngày 05/03/2027.",
        "Hợp đồng có hiệu lực kể từ ngày ký.",
        "Giao hàng từ ngày 06/03/2026 đến ngày 10/03/2026 tại kho.",
    ],
)
def test_payment_and_delivery_dates_are_not_the_period(line: str) -> None:
    fields = read_fields(_with_line(line))
    assert by_name(fields, START_DATE) is None
    assert by_name(fields, END_DATE) is None


def test_duration_is_read_as_written_and_no_end_date_is_computed() -> None:
    fields = read_fields(_with_line("Thời hạn thực hiện: 12 tháng kể từ ngày ký."))
    duration = by_name(fields, DURATION)
    assert duration is not None
    assert duration.value == "12 tháng kể từ ngày ký"
    assert duration.raw == "12 tháng kể từ ngày ký"
    assert by_name(fields, END_DATE) is None


def test_payment_period_and_warranty_are_not_a_duration() -> None:
    fields = read_fields(
        _with_line("Bên mua trả trong vòng 30 ngày.\nBảo hành: 12 tháng kể từ ngày nghiệm thu.")
    )
    assert by_name(fields, DURATION) is None


@pytest.mark.parametrize(
    ("line", "term"),
    [
        ("Thời hạn thuê: 5 năm, có thể gia hạn theo thỏa thuận.", "5 năm"),
        ("Hợp đồng này có hiệu lực trong 12 tháng kể từ ngày ký.", "12 tháng"),
        ("Hợp đồng có hiệu lực trong vòng 02 (hai) năm.", "02 (hai) năm"),
        ("Thời hạn của hợp đồng này là 24 tháng.", "24 tháng"),
    ],
)
def test_a_term_inside_a_sentence_is_read_to_check(line: str, term: str) -> None:
    field = by_name(read_fields(_with_line(line)), DURATION)
    assert field is not None
    assert (field.value, field.level) == (term, FieldLevel.CHECK)


def test_an_expiry_or_payment_term_is_no_duration() -> None:
    lines = "Hợp đồng hết hiệu lực trong 30 ngày.\nThời hạn thanh toán: 15 ngày."
    assert by_name(read_fields(_with_line(lines)), DURATION) is None


def test_period_fields_carry_page_and_span_of_their_passage() -> None:
    text = _with_line(
        "Thời hạn hiệu lực: từ ngày 06/03/2026 đến ngày 05/03/2027.\nThời hạn: 2 năm."
    )
    for name in (START_DATE, END_DATE, DURATION):
        field = by_name(read_fields(text), name)
        assert field is not None
        assert field.span is not None
        assert text[field.span.start : field.span.end] == field.raw


# M15-T39 step 5: the label of the term may follow an article number and say "thực hiện hợp đồng".
@pytest.mark.parametrize(
    ("line", "value"),
    [
        ("ĐIỀU 7. Thời gian thực hiện hợp đồng: 180 ngày", "180 ngày"),
        ("Điều 7: Thời gian thực hiện hợp đồng: 180 ngày", "180 ngày"),
        ("Thời gian thực hiện hợp đồng: 180 ngày", "180 ngày"),
        ("Thời gian thực hiện hợp đồng: theo từng đơn hàng", None),
        ("Thời gian thanh toán: 30 ngày", None),
    ],
)
def test_term_label_with_article_number_and_contract_wording(line: str, value: str | None) -> None:
    field = by_name(read_fields(_with_line(line)), DURATION)
    if value is None:
        assert field is None
    else:
        assert field is not None
        assert (field.value, field.level) == (value, FieldLevel.SURE)


# M15-T40 step 7: an authorisation gives no period; on a scan a unit may have one wrong letter.
@pytest.mark.parametrize(
    "line",
    [
        "Ủy quyền cho ông Demo, có hiệu lực từ ngày 06/03/2026 đến ngày 05/03/2027.",
        "Giấy ủy quyền số 9 có hiệu lực từ ngày 06/03/2026 đến ngày 05/03/2027.",
    ],
)
def test_an_authorisation_gives_no_start_or_end_date(line: str) -> None:
    fields = read_fields(_with_line(line))
    assert by_name(fields, START_DATE) is None
    assert by_name(fields, END_DATE) is None


def test_scanned_term_unit_with_one_wrong_letter_is_repaired_to_check() -> None:
    line = "DIEU 7. Thời gian thực hiện hợp đồng: 365 ngờy."
    field = by_name(read_fields(_with_line(line), source=RecordSource.SCAN), DURATION)
    assert field is not None
    assert (field.value, field.raw, field.level) == ("365 ngày", "365 ngờy", FieldLevel.CHECK)
    assert OCR_LETTER in field.reasons


def test_text_term_unit_with_a_wrong_letter_is_no_duration() -> None:
    line = "DIEU 7. Thời gian thực hiện hợp đồng: 365 ngờy."
    assert by_name(read_fields(_with_line(line)), DURATION) is None
