"""Wide contract families, cover and piecework (M15-T20, batch B): insurance and piecework.

Insurance has a one-line title, "Hợp đồng số:" with a year-and-digits number, a "Được lập ngày"
signing line, parties whose names come from a label list ("Tên công ty :"), a sum insured as
the contract value ("Trị giá hợp đồng"), a term in months and a payment article. Piecework
("giao khoán") has parties with roles "Bên giao khoán" and "Bên nhận khoán" and their names on
the next line, parts headed "Mục N", clauses headed "Khoản N" and a period line that gives the
start and the end. Traps: a sum insured limit, an insurance premium, a report date, a licence.
Every name, address and tax code is fictional.
"""

from __future__ import annotations

import random
from datetime import date
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
    add_article,
    add_clauses,
    contract_number,
    date_field,
    random_date,
    random_vnd,
    text_field,
    value_field,
    vnd_text,
    words_vnd,
    written_date,
)
from docsearch_testkit.contract_wide_common import fake_tax
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    DURATION,
    END_DATE,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
    Split,
)

INSURANCE_TITLE: Final = "HỢP ĐỒNG BẢO HIỂM TÀI SẢN"
INSURANCE_PAYMENT: Final = (
    "Bên mua bảo hiểm thanh toán toàn bộ phí bảo hiểm một lần trong vòng 15 ngày kể từ ngày "
    "nhận hóa đơn; quá hạn thì hợp đồng tạm đình chỉ."
)
PIECEWORK_TITLE: Final = "HỢP ĐỒNG GIAO KHOÁN"
PIECEWORK_PAYMENT: Final = (
    "Bên giao khoán thanh toán hai đợt:\n"
    "- Đợt 1: 50% giá trị khoán sau khi ký hợp đồng;\n"
    "- Đợt 2: 50% còn lại sau khi nghiệm thu khối lượng hoàn thành."
)


def insurance(rng: random.Random) -> Draft:
    """Property insurance. Traps: a limit of liability, a premium, a report date."""
    b = DraftBuilder("insurance", Split.TUNING, CONTRACT)
    b.line(INSURANCE_TITLE, text_field(TITLE, INSURANCE_TITLE))
    year = rng.choice(CONTRACT_YEARS)
    number = f"{year}-{rng.randint(1, 9999):04d}"
    b.line(f"Hợp đồng số: {number}", text_field(CONTRACT_NUMBER, number))
    signed = random_date(rng, CONTRACT_YEARS)
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Được lập ngày {signed_text.text} tại Thành phố Ví Dụ.",
        date_field(SIGNING_DATE, signed_text),
    )
    _labelled_party(b, rng, "Bên mua bảo hiểm:", "Bên mua bảo hiểm", 0)
    _labelled_party(b, rng, "Bên bảo hiểm:", "Bên bảo hiểm", 1)
    add_article(b, 1, "Đối tượng bảo hiểm")
    total = random_vnd(rng, 600_000_000, 900_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Trị giá hợp đồng: {amount} (Bằng chữ: {words_vnd(total)}). Số tiền bảo hiểm tối đa "
        f"{vnd_text(random_vnd(rng, 900_000_000, 990_000_000), 'đồng')} là giới hạn trách nhiệm.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(f"Phí bảo hiểm: {vnd_text(random_vnd(rng, 9_000_000, 12_000_000), 'đồng')}.")
    add_article(b, 2, "Thời hạn bảo hiểm")
    b.line("Thời hạn bảo hiểm: 12 tháng.", text_field(DURATION, "12 tháng"))
    b.line(f"Biên bản giám định lập ngày {written_date(signed, long_form=False).text}.")
    add_article(b, 3, "Thanh toán phí")
    b.line(INSURANCE_PAYMENT, text_field(PAYMENT_TERMS, INSURANCE_PAYMENT))
    add_article(b, 4, "Điều khoản chung")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def _labelled_party(
    b: DraftBuilder, rng: random.Random, heading: str, role: str, index: int
) -> None:
    """A party whose name follows a label such as "Tên công ty :" on its own line."""
    name = corpus.company_name(rng)
    b.line(heading, text_field(PARTY_ROLE, role, index))
    b.line(f"Tên công ty : {name}", text_field(PARTY_NAME, name, index))
    tax = fake_tax(rng)
    b.line(f"Mã số thuế : {tax}", text_field(PARTY_TAX_CODE, tax, index))
    b.line(f"Địa chỉ : {corpus.address(rng)}")


def piecework(rng: random.Random) -> Draft:
    """Piecework contract. Traps: a report date, a licence date, a value written as a package."""
    b = DraftBuilder("piecework", Split.TUNING, CONTRACT)
    b.line(PIECEWORK_TITLE, text_field(TITLE, PIECEWORK_TITLE))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐGK")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Hôm nay, {signed_text.text}, hai bên gồm:", date_field(SIGNING_DATE, signed_text))
    _piecework_party(b, rng, "Bên giao khoán:", "Bên giao khoán", 0)
    _piecework_party(b, rng, "Bên nhận khoán:", "Bên nhận khoán", 1)
    b.line("Mục 1. Phạm vi giao khoán")
    b.line("Khoản 1. Bên nhận khoán thực hiện toàn bộ khối lượng công việc theo hồ sơ thiết kế.")
    total = random_vnd(rng, 80_000_000, 120_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Khoản 2. Giá trọn gói: {amount}, chưa bao gồm thuế GTGT. Giấy phép hành nghề số "
        "77/GP-HN ngày 02/02/2024 là bản sao có công chứng.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(
        "Thời hạn giao khoán: từ ngày 01/03/2026 đến ngày 31/08/2026.",
        date_field(START_DATE, written_date(date(2026, 3, 1), long_form=False)),
        date_field(END_DATE, written_date(date(2026, 8, 31), long_form=False)),
    )
    b.line("Mục 2. Thanh toán")
    b.line(PIECEWORK_PAYMENT, text_field(PAYMENT_TERMS, PIECEWORK_PAYMENT))
    b.line("Mục 3. Điều khoản thi hành")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def _piecework_party(
    b: DraftBuilder, rng: random.Random, heading: str, role: str, index: int
) -> None:
    """A party with its name on the line under the role heading."""
    name = corpus.company_name(rng)
    b.line(heading, text_field(PARTY_ROLE, role, index))
    b.line(name, text_field(PARTY_NAME, name, index))
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    tax = fake_tax(rng)
    b.line(f"Mã số doanh nghiệp: {tax}", text_field(PARTY_TAX_CODE, tax, index))


PIECEWORK: Final[Family] = Family("piecework", Split.TUNING, piecework)
INSURANCE: Final[Family] = Family("insurance", Split.TUNING, insurance)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (INSURANCE, PIECEWORK)
