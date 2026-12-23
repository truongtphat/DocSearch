"""Where the wider wordings of the contract reader (M15-T20) must stop: one paper per limit.

The wider rules read more layouts; these tests hold the values that must not be read, or must not
be sure. Names are fictional.
"""

from __future__ import annotations

import pytest

from docsearch.domain.document_fields import FieldLevel
from docsearch.domain.document_lists import CONTRACT_VALUE, PAYMENT_TERMS, SIGNING_DATE
from docsearch.fields.contracts import ContractReader
from tests.unit.fields.contracts.support import by_name, doc, read_fields

TERMS = "Trong 30 ngày kể từ ngày giao hàng."


def _english(title: str, first: str = "The Seller", second: str = "The Buyer") -> str:
    return "\n".join(
        [
            title,
            f"{first}:",
            "Name: Demo Supply Company Limited",
            f"{second}:",
            "Name: Demo Trading Company Limited",
            "Article 1. Goods",
        ]
    )


@pytest.mark.parametrize(
    "title",
    [
        "NOTICE OF TERMINATION OF CONTRACT",
        "MINUTES OF LIQUIDATION OF CONTRACT",
        "REQUEST FOR AGREEMENT",
        "TERMINATION OF CONTRACT",
        "COMMENTS ON THE DRAFT CONTRACT",
    ],
)
def test_an_english_paper_about_a_contract_is_refused(title: str) -> None:
    assert ContractReader().recognise(doc(_english(title))) is False


@pytest.mark.parametrize(
    ("first", "second"),
    [("The Supplier", "The Customer"), ("The Lessor", "The Lessee"), ("Party A", "Party B")],
)
def test_usual_english_roles_are_parties(first: str, second: str) -> None:
    assert ContractReader().recognise(doc(_english("SUPPLY CONTRACT", first, second))) is True


def test_an_accented_name_does_not_make_an_english_date_sure() -> None:
    paper = "\n".join(
        [
            "SUPPLY CONTRACT",
            "This contract is made on 03/04/2026 between the parties.",
            "The Seller:",
            "Name: Công ty TNHH Demo Nam Hà",
        ]
    )
    signing = by_name(read_fields(paper), SIGNING_DATE)
    assert signing is not None and signing.level is FieldLevel.CHECK


@pytest.mark.parametrize("unit", ["đồng/tháng", "đồng / tháng", "đồng mỗi tháng", "VND/năm"])
def test_a_price_for_a_period_is_no_contract_value(unit: str) -> None:
    assert by_name(read_fields(f"Phí dịch vụ: 5.000.000 {unit}."), CONTRACT_VALUE) is None


@pytest.mark.parametrize(
    ("label", "following"),
    [
        ("4. Thanh toán:", "5. Bảo hành: 12 tháng kể từ ngày giao."),
        ("4 Thanh toán:", "5. Bảo hành máy móc trong 12 tháng."),
        ("4.1. Thanh toán:", "4.2. Bảo hành máy móc trong 12 tháng."),
        ("- Thanh toán:", "- Bảo hành: 12 tháng."),
        ("Thanh toán:", "5. Bảo hành máy móc trong 12 tháng."),
    ],
)
def test_the_next_line_of_the_labels_own_list_is_not_payment(label: str, following: str) -> None:
    payment = by_name(read_fields(f"{label} {TERMS}\n{following}"), PAYMENT_TERMS)
    assert payment is not None and payment.value == TERMS


@pytest.mark.parametrize(
    ("label", "marks"),
    [
        ("4. Thanh toán:", ("1.", "2.")),
        ("4. Thanh toán:", ("4.1.", "4.2.")),
        ("4. Thanh toán:", ("-", "-")),
        ("- Thanh toán:", ("+", "+")),
    ],
)
def test_a_list_below_the_label_is_payment(label: str, marks: tuple[str, str]) -> None:
    lines = [label, f"{marks[0]} Đợt 1: 30%.", f"{marks[1]} Đợt 2: 70%.", "5. Bảo hành: 12 tháng."]
    payment = by_name(read_fields("\n".join(lines)), PAYMENT_TERMS)
    assert payment is not None
    assert str(payment.value).endswith("Đợt 2: 70%.")


def test_a_list_that_runs_into_the_next_clause_number_is_not_sure() -> None:
    lines = ["3. Thanh toán:", "1. Đợt 1.", "2. Đợt 2.", "3. Đợt 3.", "4. Bảo hành 12 tháng."]
    payment = by_name(read_fields("\n".join(lines)), PAYMENT_TERMS)
    assert payment is not None
    assert "Bảo hành" not in str(payment.value)
    assert payment.level is FieldLevel.CHECK
