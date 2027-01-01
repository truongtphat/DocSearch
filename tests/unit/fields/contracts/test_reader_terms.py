"""Payment terms on forms the testkit does not hold (M15-T47, step 1).

Each table has usual forms, which must give the value as written with no doubt but
``confirm_payment`` (D-132), and near misses, which must give no value or one with another doubt.
The forms are fictional and written for these rules; no testkit company or sentence is used.
"""

from __future__ import annotations

import pytest

from docsearch.domain.document_lists import PAYMENT_TERMS
from docsearch.fields.contracts.payment import CONFIRM_PAYMENT, SEVERAL_PAYMENTS, UNSURE_PAYMENT
from tests.unit.fields.contracts.payment_near_wordings import PAYMENT_NEAR_MISSES
from tests.unit.fields.contracts.payment_wordings import PAYMENT_BETWEEN, PAYMENT_USUAL
from tests.unit.fields.contracts.terms_support import (
    CHECK,
    article,
    field_of,
)

PAYMENT_HEADING = "Điều 3. Phương thức thanh toán"
# The rules have no doubt of their own: no payment term is sure, a person confirms it (D-132).
ONLY_CONFIRM = (CONFIRM_PAYMENT,)


# ---------------------------------------------------------------- step 1: payment terms


@pytest.mark.parametrize(
    ("form", "body", "expected"), PAYMENT_USUAL, ids=[item[0] for item in PAYMENT_USUAL]
)
def test_usual_payment_form_is_read_as_written(
    form: str, body: tuple[str, ...], expected: str
) -> None:
    field = field_of(PAYMENT_TERMS, *article(PAYMENT_HEADING, *body))
    assert field is not None, form
    assert (field.value, field.level, field.reasons) == (expected, CHECK, ONLY_CONFIRM), form


@pytest.mark.parametrize(
    ("form", "body"), PAYMENT_NEAR_MISSES, ids=[item[0] for item in PAYMENT_NEAR_MISSES]
)
def test_near_miss_gives_no_payment_value(form: str, body: tuple[str, ...]) -> None:
    field = field_of(PAYMENT_TERMS, *article(PAYMENT_HEADING, *body))
    assert field is None or (field.level is CHECK and CONFIRM_PAYMENT not in field.reasons), form


@pytest.mark.parametrize(
    ("form", "lines", "expected"), PAYMENT_BETWEEN, ids=[item[0] for item in PAYMENT_BETWEEN]
)
def test_payment_sentence_between_other_lines_is_its_own_passage(
    form: str, lines: tuple[str, ...], expected: str
) -> None:
    field = field_of(PAYMENT_TERMS, *article(PAYMENT_HEADING, *lines))
    assert field is not None, form
    assert (field.value, field.level, field.reasons) == (expected, CHECK, ONLY_CONFIRM), form


def test_two_payment_sentences_under_one_heading_give_the_first_to_check() -> None:
    field = field_of(
        PAYMENT_TERMS,
        *article(
            PAYMENT_HEADING,
            "Bên A thanh toán 30% khi ký hợp đồng.",
            "Bên B thanh toán 70% khi nghiệm thu.",
        ),
    )
    assert field is not None
    assert field.value == "Bên A thanh toán 30% khi ký hợp đồng."
    assert field.level is CHECK
    assert SEVERAL_PAYMENTS in field.reasons


def test_bilingual_label_is_a_payment_label() -> None:
    field = field_of(
        PAYMENT_TERMS,
        "Payment terms / Điều kiện thanh toán: Party B shall pay within thirty days of invoice.",
    )
    assert field is not None
    assert field.value == "Party B shall pay within thirty days of invoice."


def test_payment_heading_of_wages_is_a_payment_article() -> None:
    field = field_of(
        PAYMENT_TERMS,
        *article(
            "Điều 4. Tiền lương",
            "Mức lương cơ bản là 9.000.000 đồng mỗi tháng.",
            "Tiền lương được trả vào ngày 05 hằng tháng bằng chuyển khoản.",
        ),
    )
    assert field is not None
    assert field.value == "Tiền lương được trả vào ngày 05 hằng tháng bằng chuyển khoản."
    assert (field.level, field.reasons) == (CHECK, ONLY_CONFIRM)


def test_a_sentence_that_is_no_payment_beside_a_payment_does_not_make_several() -> None:
    field = field_of(
        PAYMENT_TERMS,
        *article(
            PAYMENT_HEADING,
            "Bên A thanh toán 30% khi ký hợp đồng.",
            "Hồ sơ thanh toán gồm hóa đơn và biên bản nghiệm thu.",
            "Đồng tiền thanh toán là đồng Việt Nam.",
        ),
    )
    assert field is not None
    assert field.value == "Bên A thanh toán 30% khi ký hợp đồng."
    assert (field.level, field.reasons) == (CHECK, ONLY_CONFIRM)
    assert SEVERAL_PAYMENTS not in field.reasons


def test_sure_payer_sentence_beside_a_non_payer_sentence_is_the_value() -> None:
    field = field_of(
        PAYMENT_TERMS,
        *article(
            PAYMENT_HEADING,
            "Bên bán xuất hóa đơn trong vòng 7 ngày sau khi bên mua thanh toán.",
            "Bên A thanh toán 30% khi ký hợp đồng.",
        ),
    )
    assert field is not None
    assert field.value == "Bên A thanh toán 30% khi ký hợp đồng."
    assert (field.level, field.reasons) == (CHECK, ONLY_CONFIRM)
    assert SEVERAL_PAYMENTS not in field.reasons


def test_non_payer_sentence_first_does_not_take_the_place_of_the_sure_one() -> None:
    field = field_of(
        PAYMENT_TERMS,
        *article(
            PAYMENT_HEADING,
            "Bên bán gửi đề nghị thanh toán trước ngày 25 hằng tháng.",
            "Bên B thanh toán 70% khi nghiệm thu.",
        ),
    )
    assert field is not None
    assert field.value == "Bên B thanh toán 70% khi nghiệm thu."
    assert (field.level, field.reasons) == (CHECK, ONLY_CONFIRM)


def test_payer_without_a_recognised_when_or_how_is_check_with_its_reason() -> None:
    field = field_of(
        PAYMENT_TERMS, *article(PAYMENT_HEADING, "Bên A thanh toán theo hợp đồng này.")
    )
    assert field is not None
    assert field.level is CHECK
    assert UNSURE_PAYMENT in field.reasons
