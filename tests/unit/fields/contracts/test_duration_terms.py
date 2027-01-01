"""Duration on forms the testkit does not hold (M15-T47, step 3).

Usual forms give the term as written; near misses (warranty, payment, delivery and complaint
periods) give no value, and words that differ from the digits make it a value to check. Fictional
forms only, written for these rules.
"""

from __future__ import annotations

import pytest

from docsearch.domain.document_lists import DURATION
from docsearch.fields.contracts.duration import WORDS_DIGITS
from tests.unit.fields.contracts.support import SALE_HEADER, SALE_PARTIES, by_name, read_fields
from tests.unit.fields.contracts.terms_support import (
    CHECK,
    SURE,
    article,
    field_of,
    field_titled,
    is_no_value_or_check,
)

# ---------------------------------------------------------------- step 3: duration

DURATION_USUAL: list[tuple[str, str, str]] = [
    (
        "words and digits, then the start",
        "Thời hạn hợp đồng: mười hai (12) tháng kể từ ngày ký.",
        "mười hai (12) tháng kể từ ngày ký",
    ),
    ("short term in years", "Thời hạn: ba (03) năm.", "ba (03) năm"),
    ("digits then words", "Thời gian thực hiện: 12 (mười hai) tháng.", "12 (mười hai) tháng"),
    ("contract term in months", "Thời hạn hợp đồng: 24 tháng.", "24 tháng"),
    ("time of performance", "Thời gian thực hiện: 18 tháng.", "18 tháng"),
    ("kỳ hạn label, months", "Kỳ hạn: 36 tháng.", "36 tháng"),
    ("validity of the contract", "Hợp đồng có hiệu lực: 12 tháng.", "12 tháng"),
    (
        "words and digits of the contract term",
        "Thời hạn hợp đồng: mười tám (18) tháng kể từ ngày ký.",
        "mười tám (18) tháng kể từ ngày ký",
    ),
    ("performance time of the contract", "Thời gian thực hiện hợp đồng: 9 tháng.", "9 tháng"),
    ("kỳ hạn label", "Kỳ hạn: 12 tháng.", "12 tháng"),
    ("validity label", "Hợp đồng có hiệu lực: 24 tháng.", "24 tháng"),
    (
        "appendix term",
        "Thời hạn phụ lục: mười hai (12) tháng kể từ ngày ký.",
        "mười hai (12) tháng kể từ ngày ký",
    ),
    (
        "framework term",
        "Thời hạn hợp đồng khung: ba (03) năm kể từ ngày ký.",
        "ba (03) năm kể từ ngày ký",
    ),
    (
        "clause until the work is done",
        "Thời hạn: cho đến khi hai bên hoàn thành nghĩa vụ theo biên bản nghiệm thu.",
        "cho đến khi hai bên hoàn thành nghĩa vụ theo biên bản nghiệm thu",
    ),
    (
        "clause until the delivery",
        "Thời hạn hợp đồng: đến khi giao đủ hàng theo đơn đặt.",
        "đến khi giao đủ hàng theo đơn đặt",
    ),
    ("term with a units word", "Thời hạn thực hiện: 6 tháng.", "6 tháng"),
]

DURATION_NEAR_MISSES: list[tuple[str, str]] = [
    ("warranty period", "Thời hạn bảo hành: 12 tháng."),
]


@pytest.mark.parametrize(
    ("form", "line", "value"), DURATION_USUAL, ids=[item[0] for item in DURATION_USUAL]
)
def test_usual_duration_form_is_read_as_written(form: str, line: str, value: str) -> None:
    field = field_of(DURATION, *article("Điều 3. Thời hạn", line))
    assert field is not None, form
    assert (field.value, field.level) == (value, SURE), form


@pytest.mark.parametrize(
    ("form", "line"), DURATION_NEAR_MISSES, ids=[item[0] for item in DURATION_NEAR_MISSES]
)
def test_near_miss_gives_no_duration(form: str, line: str) -> None:
    field = field_of(DURATION, *article("Điều 3. Thời hạn", line))
    assert is_no_value_or_check(field), form


def test_words_that_differ_from_the_digits_make_the_duration_check() -> None:
    field = field_of(DURATION, "Thời hạn hợp đồng: mười hai (10) tháng.")
    assert field is not None
    assert field.level is CHECK
    assert WORDS_DIGITS in field.reasons


def test_two_labelled_terms_that_differ_make_the_duration_check() -> None:
    field = field_of(
        DURATION,
        "Thời hạn hợp đồng: 12 tháng.",
        "Thời hạn thực hiện: 24 tháng.",
    )
    assert field is not None
    assert field.level is CHECK


@pytest.mark.parametrize(
    ("title", "line", "value"),
    [
        ("HỢP ĐỒNG BẢO HIỂM", "Thời hạn bảo hiểm: 12 tháng.", "12 tháng"),
        ("HỢP ĐỒNG BẢO TRÌ", "Thời hạn bảo trì: 24 tháng.", "24 tháng"),
        ("HỢP ĐỒNG GIA CÔNG", "Thời gian gia công: 20 ngày.", "20 ngày"),
        (
            "HỢP ĐỒNG THUÊ MẶT BẰNG",
            "Thời hạn thuê: 90 ngày kể từ ngày bàn giao mặt bằng.",
            "90 ngày kể từ ngày bàn giao mặt bằng",
        ),
        ("HỢP ĐỒNG THI CÔNG", "Thời gian thi công: 45 ngày.", "45 ngày"),
        ("HỢP ĐỒNG VAY", "Thời hạn vay: 12 tháng.", "12 tháng"),
        (
            "HỢP ĐỒNG THỬ VIỆC",
            "Thời gian thử việc: sáu mươi (60) ngày kể từ ngày ký.",
            "sáu mươi (60) ngày kể từ ngày ký",
        ),
    ],
    ids=["insurance", "maintenance", "processing", "lease", "construction", "loan", "probation"],
)
def test_object_term_is_sure_when_the_subject_names_the_same_object(
    title: str, line: str, value: str
) -> None:
    field = field_titled(title, DURATION, *article("Điều 3. Thời hạn", line))
    assert field is not None
    assert (field.value, field.level) == (value, SURE)


def test_probation_term_of_an_employment_contract_is_not_the_duration() -> None:
    field = field_titled(
        "HỢP ĐỒNG LAO ĐỘNG", DURATION, *article("Điều 3. Thời hạn", "Thời hạn thử việc: 60 ngày.")
    )
    assert is_no_value_or_check(field)


def test_term_of_a_paper_the_preamble_refers_to_is_not_the_subject() -> None:
    text = "\n".join(
        [
            *SALE_HEADER,
            "Căn cứ hợp đồng bảo hiểm số 12/2025, các bên thống nhất ký hợp đồng.",
            *SALE_PARTIES,
            *article("Điều 3. Thời hạn", "Thời hạn bảo hiểm: 12 tháng."),
        ]
    )
    assert is_no_value_or_check(by_name(read_fields(text), DURATION))


@pytest.mark.parametrize(
    "title",
    [
        "HỢP ĐỒNG LAO ĐỘNG",
        "HỢP ĐỒNG LAO ĐỘNG CÓ THỜI HẠN",
        "HỢP ĐỒNG LAO ĐỘNG THỜI VỤ",
        "HỢP ĐỒNG LAO ĐỘNG KHÔNG XÁC ĐỊNH THỜI HẠN",
    ],
)
def test_probation_term_is_to_check_in_any_employment_title(title: str) -> None:
    field = field_titled(
        title, DURATION, *article("Điều 3. Thời hạn", "Thời hạn thử việc: 60 ngày.")
    )
    assert is_no_value_or_check(field)


@pytest.mark.parametrize(
    "line",
    [
        "Thời gian làm việc: 6 ngày.",
        "Thời hạn thuê: 3 tháng.",
        "Thời hạn thử việc: 60 ngày.",
        "Thời hạn vay: 12 tháng.",
        "Thời gian thi công: 45 ngày.",
        "Thời hạn lao động: 2 năm.",
    ],
)
def test_object_term_of_a_sale_contract_is_to_check(line: str) -> None:
    field = field_titled("HỢP ĐỒNG MUA BÁN HÀNG HÓA", DURATION, *article("Điều 3. Thời hạn", line))
    assert field is not None
    assert field.level is CHECK


@pytest.mark.parametrize(
    ("title", "line", "value"),
    [
        ("HỢP ĐỒNG THUÊ KHO", "Thời hạn thuê: 12 tháng.", "12 tháng"),
        ("HỢP ĐỒNG THỬ VIỆC", "Thời gian thử việc: 60 ngày.", "60 ngày"),
        ("HỢP ĐỒNG THI CÔNG", "Thời gian thi công: 90 ngày.", "90 ngày"),
        ("HỢP ĐỒNG VAY TIỀN", "Kỳ hạn vay: 12 tháng.", "12 tháng"),
    ],
)
def test_object_term_is_sure_when_the_title_names_the_object(
    title: str, line: str, value: str
) -> None:
    field = field_titled(title, DURATION, *article("Điều 3. Thời hạn", line))
    assert field is not None
    assert (field.value, field.level) == (value, SURE)


def test_working_hours_in_an_employment_contract_is_to_check() -> None:
    field = field_titled(
        "HỢP ĐỒNG LAO ĐỘNG", DURATION, *article("Điều 3. Thời hạn", "Thời gian làm việc: 6 ngày.")
    )
    assert field is not None
    assert field.level is CHECK
