"""Wide contract family, tuning (M15-T39): a sale of supplies to a bidder and an investor.

The parties are headings with the descriptive role in a bracket and the name on the same line:
"Nhà thầu (Bên bán): X" and "Chủ đầu tư (Bên mua): Y". Each party has a label line per field, the
label written with a tab before its colon ("Mã số thuế\\t: ..."); the address is long enough to
wrap, and it is followed by a phone, an account and bank line, a tax code and a representative.
The value is an article, the payment is two dash items, and the term is the article heading
"ĐIỀU n. Thời gian thực hiện hợp đồng: <n> ngày". There is no start date. Every name, address
and tax code is fictional (``corpus`` and ``fake_tax``).
"""

from __future__ import annotations

import random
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
)
from docsearch_testkit.contract_wide_common import fake_tax
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    DURATION,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    TITLE,
    Split,
)

BID_TITLE: Final = "HỢP ĐỒNG MUA BÁN"
BID_PAYMENT: Final = (
    "Thanh toán như sau:\n"
    "- Đợt 1: 30% giá trị hợp đồng sau khi ký;\n"
    "- Đợt 2: 70% giá trị còn lại khi nghiệm thu."
)
BID_PHONE: Final = "000 000 0000"
BID_TERM_DAYS: Final = (90, 120, 180, 240)
BID_ADDRESS_PREFIX: Final = "Số 12 Đường Ví Dụ, Khu Công Nghiệp Demo, "


def _party(b: DraftBuilder, rng: random.Random, heading: str, role: str, index: int) -> None:
    """One party: the heading with its name, then the label lines in their order."""
    name = corpus.company_name(rng)
    tax = fake_tax(rng)
    b.line(
        f"{heading} {name}",
        text_field(PARTY_ROLE, role, index),
        text_field(PARTY_NAME, name, index),
    )
    b.line(f"Địa chỉ\t: {BID_ADDRESS_PREFIX}{corpus.address(rng)}")
    b.line(f"Điện thoại\t: {BID_PHONE}")
    account = rng.randint(100000, 999999)
    b.line(f"Tài khoản\t: {account} Tại Ngân hàng Demo, chi nhánh Cà Mau")
    b.line(f"Mã số thuế\t: {tax}", text_field(PARTY_TAX_CODE, tax, index))
    b.line(f"Đại diện\t: {corpus.person_name(rng)}")


def bid_supply(rng: random.Random) -> Draft:
    """Supply sale to a bidder and an investor. Traps: a wrapped address, a bank line, a tab."""
    b = DraftBuilder("bid_supply", Split.TUNING, CONTRACT)
    b.line(BID_TITLE, text_field(TITLE, BID_TITLE))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐMB")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Hôm nay, {signed_text.text}, chúng tôi gồm:", date_field(SIGNING_DATE, signed_text))
    _party(b, rng, "Nhà thầu (Bên bán):", "Bên bán", 0)
    _party(b, rng, "Chủ đầu tư (Bên mua):", "Bên mua", 1)
    add_article(b, 1, "Đối tượng hợp đồng")
    b.line("Bên bán cung cấp hàng hóa theo danh mục đính kèm và đúng tiến độ đã thống nhất.")
    add_article(b, 2, "Giá trị hợp đồng")
    total = random_vnd(rng, 40_000_000, 70_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Giá hợp đồng: {amount}, đã bao gồm thuế giá trị gia tăng.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    add_article(b, 3, "Thanh toán")
    b.line(BID_PAYMENT, text_field(PAYMENT_TERMS, BID_PAYMENT))
    days = f"{rng.choice(BID_TERM_DAYS)} ngày"
    b.line(f"ĐIỀU 4. Thời gian thực hiện hợp đồng: {days}", text_field(DURATION, days))
    b.line("Hợp đồng có hiệu lực kể từ ngày ký.")
    add_article(b, 5, "Điều khoản thi hành")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


BID_SUPPLY: Final[Family] = Family("bid_supply", Split.TUNING, bid_supply)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (BID_SUPPLY,)
