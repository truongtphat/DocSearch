"""Held-out families of the synthetic contracts (M15-T02): used only to measure, never to tune.

Rules and tests of product code must not name this module or these families (guard test
``tests/unit/testkit/test_held_out_guard.py``). Labels here are not used by the tuning families:
at least three field labels per family are new. Traps marked in the plan are present here:
other amounts (loan), other dates (freight legal basis, loan ID card), a duration instead of an
end date (freight), and a law number that looks like a contract number (freight).
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_held_out_loan import loan
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
    add_clauses,
    add_national_header,
    contract_number,
    date_field,
    party_block,
    random_date,
    random_vnd,
    text_field,
    usd_text,
    value_field,
    vnd_text,
    words_usd,
    written_date,
    year_end,
)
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

HELD_OUT: Final = Split.HELD_OUT
LAW_TEXT: Final = "Luật số 91/2015/QH13"
TRANSPORT_PAYMENT: Final = (
    "Bên gửi hàng trả đủ cước trong vòng 10 ngày sau khi nhận đủ chứng từ giao nhận hợp lệ."
)
BILINGUAL_PAYMENT: Final = (
    "Party B shall pay the fee within thirty (30) days after receiving a valid invoice."
)
LOAN_PAYMENT: Final = (
    "Bên vay trả nợ gốc và lãi theo từng kỳ, đúng ngày đã thỏa thuận trong lịch trả nợ."
)
ENGLISH_CLAUSES: Final[tuple[str, ...]] = (
    "1. Scope: Party A shall maintain the equipment listed in Appendix 1 at the sites agreed "
    "in writing.",
    "2. Response: Party A shall attend a reported fault within one working day of the report.",
    "3. Records: Party A shall keep a written log of each visit and give a copy to Party B.",
    "4. Access: Party B shall give Party A safe access to the equipment during working hours.",
    "5. Warranty: spare parts fitted by Party A carry the warranty stated in Appendix 2.",
    "6. Confidentiality: each party keeps the other party's technical data confidential.",
)


def freight(rng: random.Random) -> Draft:
    """Road freight. Traps: a law number and a legal-basis date; duration without end date."""
    b = DraftBuilder("freight", HELD_OUT, CONTRACT)
    add_national_header(b)
    title = "HỢP ĐỒNG VẬN CHUYỂN HÀNG HÓA ĐƯỜNG BỘ"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "VTHD-TV")
    b.line(f"Mã hợp đồng vận tải: {number}", text_field(CONTRACT_NUMBER, number))
    licence_date = written_date(random_date(rng, (2019, 2020)), long_form=False)
    b.line(
        f"Căn cứ {LAW_TEXT} và giấy phép kinh doanh vận tải bằng xe ô tô được cấp ngày "
        f"{licence_date.text}, các bên ký kết hợp đồng này."
    )
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Ký kết tại Thành phố Ví Dụ vào {signed_text.text}.",
        date_field(SIGNING_DATE, signed_text),
    )
    sender = corpus.company_name(rng)
    sender_tax = corpus.fake_mst(rng)
    b.line(
        f'{sender} (sau đây gọi là "Bên gửi hàng").',
        text_field(PARTY_NAME, sender, 0),
        text_field(PARTY_ROLE, "Bên gửi hàng", 0),
    )
    b.line(f"Mã số thuế: {sender_tax}.", text_field(PARTY_TAX_CODE, sender_tax, 0))
    b.line(f"Địa chỉ: {corpus.address(rng)}.")
    carrier = corpus.company_name(rng)
    carrier_tax = corpus.fake_mst(rng)
    party_block(b, "BÊN VẬN TẢI", carrier, carrier_tax, corpus.address(rng), index=1)
    start = signed + timedelta(days=10)
    start_text = written_date(start, long_form=False)
    b.line(
        f"Ngày bắt đầu vận chuyển: {start_text.text}.",
        date_field(START_DATE, start_text),
    )
    b.line(
        "Thời hạn vận chuyển: 6 tháng kể từ ngày ký.",
        text_field(DURATION, "6 tháng kể từ ngày ký"),
    )
    total = random_vnd(rng, 80_000_000, 150_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Cước vận chuyển trọn gói: {amount}.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(
        f"Điều kiện thanh toán: {TRANSPORT_PAYMENT}",
        text_field(PAYMENT_TERMS, TRANSPORT_PAYMENT),
    )
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def maintenance_bilingual(rng: random.Random) -> Draft:
    """Maintenance contract with Vietnamese and English labels; names and totals in USD."""
    b = DraftBuilder("maintenance_bilingual", HELD_OUT, CONTRACT)
    title = "MAINTENANCE SERVICE CONTRACT / HỢP ĐỒNG BẢO TRÌ THIẾT BỊ"
    b.line(title, text_field(TITLE, title))
    number = f"{rng.randint(1, 99):03d}/2026/BT-EN"
    b.line(f"Contract No. / Mã số hợp đồng: {number}", text_field(CONTRACT_NUMBER, number))
    signed = written_date(random_date(rng, CONTRACT_YEARS), long_form=False)
    b.line(f"Date of signing / Ngày ký: {signed.text}.", date_field(SIGNING_DATE, signed))
    provider = corpus.company_name(rng)
    provider_tax = corpus.fake_mst(rng)
    b.line(
        f"Party A (service provider) / Bên cung ứng: {provider}, tax code / MST: {provider_tax}.",
        text_field(PARTY_ROLE, "Party A (service provider)", 0),
        text_field(PARTY_NAME, provider, 0),
        text_field(PARTY_TAX_CODE, provider_tax, 0),
    )
    client = rng.choice(corpus.EN_COMPANIES)
    client_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line(
        f"Party B (client) / Bên sử dụng: {client}, tax code / MST: {client_tax}.",
        text_field(PARTY_ROLE, "Party B (client)", 1),
        text_field(PARTY_NAME, client, 1),
        text_field(PARTY_TAX_CODE, client_tax, 1),
    )
    value = Decimal(f"{rng.randint(5000, 30000)}.00")
    usd = usd_text(value)
    b.line(
        f"Total contract value / Tổng giá trị: {usd} ({words_usd(int(value))}).",
        value_field(CONTRACT_VALUE, value, usd),
        value_field(CURRENCY, "USD", "USD"),
    )
    start = date(signed.value.year + 1, 6, 1)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Period / Thời gian: from {start_text.text} to {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    b.line(
        f"Payment terms / Điều kiện thanh toán: {BILINGUAL_PAYMENT}",
        text_field(PAYMENT_TERMS, BILINGUAL_PAYMENT),
    )
    for clause in ENGLISH_CLAUSES:
        b.line(clause)
    add_clauses(b, rng, rng.randint(6, 8))
    return b.build()


HELD_OUT_CONTRACTS: Final[tuple[Family, ...]] = (
    Family("freight", HELD_OUT, freight),
    Family("maintenance_bilingual", HELD_OUT, maintenance_bilingual),
    Family("loan", HELD_OUT, loan),
)
