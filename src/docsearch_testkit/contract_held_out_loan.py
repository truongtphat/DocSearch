"""Held-out loan agreement of the synthetic contracts (M15-T02): used only to measure.

Split from ``contract_held_out`` to keep both modules short. Labels are new (not in the tuning
families). Traps: instalment and penalty amounts (no fields) and an ID card issue date. The
borrower is a person with no tax code; the payment passage sits under its own article heading.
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
    add_article,
    add_clauses,
    date_field,
    party_block,
    random_date,
    random_vnd,
    text_field,
    value_field,
    vnd_text,
    written_date,
    year_end,
)
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    END_DATE,
    PARTY_NAME,
    PARTY_ROLE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
    Split,
)

LOAN_PAYMENT: Final = (
    "Bên vay trả nợ gốc và lãi theo từng kỳ, đúng ngày đã thỏa thuận trong lịch trả nợ."
)


def loan(rng: random.Random) -> Draft:
    """Loan agreement. Traps: instalment and penalty amounts; an ID card issue date."""
    b = DraftBuilder("loan", Split.HELD_OUT, CONTRACT)
    title = "HỢP ĐỒNG VAY TIỀN"
    b.line(title, text_field(TITLE, title))
    signed_date = random_date(rng, CONTRACT_YEARS)
    number = f"{rng.randint(100, 999)}/{signed_date.year}/HDV-TC"
    b.line(f"Mã số hồ sơ vay: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed_date, long_form=True)
    b.line(f"Thực hiện ký kết {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    id_date = written_date(random_date(rng, (2019, 2021)), long_form=False)
    b.line(
        "Người đại diện xuất trình giấy tờ tùy thân được cấp ngày "
        f"{id_date.text} và được kiểm tra trước khi ký."
    )
    party_block(
        b,
        "BÊN CHO VAY (LENDER)",
        corpus.company_name(rng),
        corpus.fake_mst(rng),
        corpus.address(rng),
        index=0,
    )
    borrower = corpus.person_name(rng)
    b.line("BÊN VAY:", text_field(PARTY_ROLE, "BÊN VAY", 1))
    b.line(borrower, text_field(PARTY_NAME, borrower, 1))
    b.line(f"Địa chỉ: {corpus.address(rng)}. Không có mã số thuế.")
    add_article(b, 4, "Số tiền vay")
    principal = random_vnd(rng, 1_000_000_000, 3_000_000_000)
    amount = vnd_text(principal, "đồng")
    b.line(
        f"Số tiền cho vay: {amount}.",
        value_field(CONTRACT_VALUE, Decimal(principal), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    start = signed_date + timedelta(days=1)
    start_text = written_date(start, long_form=True)
    end_text = written_date(year_end(start), long_form=True)
    b.line(
        f"Kỳ hạn vay: từ {start_text.text} đến {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    add_article(b, 5, "Nghĩa vụ trả nợ")
    instalment = random_vnd(rng, 40_000_000, 90_000_000)
    b.line(f"Tiền trả góp hằng tháng (kỳ hạn một tháng): {vnd_text(instalment, 'đồng')}.")
    penalty = random_vnd(rng, 2_000_000, 6_000_000)
    b.line(f"Phạt chậm trả: {vnd_text(penalty, 'đồng')} cho mỗi lần chậm trả.")
    add_article(b, 6, "Cách thức trả nợ")
    b.line(LOAN_PAYMENT, text_field(PAYMENT_TERMS, LOAN_PAYMENT))
    add_article(b, 7, "Điều khoản chung")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()
