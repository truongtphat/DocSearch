"""Wide contract family, training (M15-T20, batch B): a training contract with a bilingual title.

The title is one line with "/" ("HỢP ĐỒNG ĐÀO TẠO / TRAINING AGREEMENT"). The parties are numbered
on one line each ("1. Bên đào tạo: X") with a tax code and an address under them. The value is
a total with a VAT remark, the term is written with short dates ("có hiệu lực kể từ ngày ... đến
hết ngày ..."), and the payment is a labelled paragraph with dash items. Traps: a tuition
receipt date, a certificate number, a deposit. Every name, address and tax code is fictional.
"""

from __future__ import annotations

import random
from datetime import timedelta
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
    written_date,
    year_end,
)
from docsearch_testkit.contract_wide_common import fake_tax
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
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

TRAINING_TITLE: Final = "HỢP ĐỒNG ĐÀO TẠO / TRAINING AGREEMENT"
TRAINING_PAYMENT: Final = (
    "Thanh toán học phí như sau:\n"
    "- Đợt 1: 50% giá trị hợp đồng khi ký hợp đồng;\n"
    "- Đợt 2: 50% giá trị còn lại trước ngày khai giảng khóa học."
)


def training(rng: random.Random) -> Draft:
    """Training contract. Traps: a receipt date, a certificate number, a deposit."""
    b = DraftBuilder("training", Split.TUNING, CONTRACT)
    b.line(TRAINING_TITLE, text_field(TITLE, TRAINING_TITLE))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐĐT")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Hà Nội, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    trainer = corpus.company_name(rng)
    trainer_tax = fake_tax(rng)
    b.line(
        f"1. Bên đào tạo: {trainer}",
        text_field(PARTY_ROLE, "Bên đào tạo", 0),
        text_field(PARTY_NAME, trainer, 0),
    )
    b.line(f"Mã số thuế: {trainer_tax}", text_field(PARTY_TAX_CODE, trainer_tax, 0))
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    learner = corpus.company_name(rng)
    learner_tax = fake_tax(rng)
    b.line(
        f"2. Bên học viên: {learner}",
        text_field(PARTY_ROLE, "Bên học viên", 1),
        text_field(PARTY_NAME, learner, 1),
    )
    b.line(f"Mã số thuế: {learner_tax}", text_field(PARTY_TAX_CODE, learner_tax, 1))
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    add_article(b, 1, "Nội dung đào tạo")
    b.line("Bên đào tạo tổ chức khóa học theo chương trình đã thống nhất bằng văn bản.")
    add_article(b, 2, "Học phí")
    total = random_vnd(rng, 40_000_000, 70_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị hợp đồng (đã bao gồm VAT): {amount}. Giấy biên nhận đóng tiền số 88 "
        f"ngày {written_date(signed, long_form=False).text} đã được lập.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    add_article(b, 3, "Thời gian đào tạo")
    start = signed + timedelta(days=1)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Hợp đồng có hiệu lực kể từ ngày {start_text.text} đến hết ngày {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    add_article(b, 4, "Thanh toán")
    b.line(TRAINING_PAYMENT, text_field(PAYMENT_TERMS, TRAINING_PAYMENT))
    add_article(b, 5, "Điều khoản thi hành")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


TRAINING: Final[Family] = Family("training", Split.TUNING, training)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (TRAINING,)
