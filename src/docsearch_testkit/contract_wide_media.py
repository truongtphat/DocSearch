"""Wide contract families, media and secrecy (M15-T20): advertising and confidentiality.

Advertising has a bilingual title on one line with "/", a number above the parties, roman
numeral party headings, and a value written as a list (subtotal, VAT, total) with a payment
label and numbered instalments. Confidentiality has a bilingual two-line title, a "Ref.:" number,
a party named with a representative and a trailing "(sau đây gọi là "Bên B")", and no contract
value at all. Traps:
law numbers and dates, a deposit, a VAT line, an effective date counted from signing. Every name,
address and tax code is fictional.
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
    date_field,
    random_date,
    random_vnd,
    text_field,
    value_field,
    vnd_text,
    written_date,
)
from docsearch_testkit.contract_wide_common import fake_tax, party_block
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    TITLE,
    Split,
)

ADS_TITLE: Final = "HỢP ĐỒNG QUẢNG CÁO / ADVERTISING CONTRACT"
ADS_PAYMENT: Final = (
    "Bên thuê thanh toán làm ba kỳ:\n"
    "- Kỳ 1: 40% giá trị hợp đồng sau khi ký hợp đồng và nhận hóa đơn;\n"
    "- Kỳ 2: 40% giá trị hợp đồng khi chiến dịch đạt một nửa thời lượng;\n"
    "- Kỳ 3: 20% còn lại trong vòng 10 ngày kể từ ngày nghiệm thu."
)
CONFIDENTIAL_TITLE: Final = "THỎA THUẬN BẢO MẬT THÔNG TIN"
CONFIDENTIAL_ENGLISH: Final = "CONFIDENTIALITY AGREEMENT"


def advertising(rng: random.Random) -> Draft:
    """Advertising contract. Traps: a subtotal and VAT before the total, a deposit, a licence."""
    b = DraftBuilder("advertising", Split.TUNING, CONTRACT)
    b.line(ADS_TITLE, text_field(TITLE, ADS_TITLE))
    signed = random_date(rng, CONTRACT_YEARS)
    number = f"HD.{signed.year % 100}.{rng.randint(1, 999):03d}/X"
    b.line(f"Số HĐ: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"TP. Hồ Chí Minh, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    party_block(
        b,
        "I. BÊN THUÊ DỊCH VỤ",
        "BÊN THUÊ DỊCH VỤ",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=0,
        tax_label="Mã số doanh nghiệp",
    )
    party_block(
        b,
        "II. BÊN CUNG ỨNG DỊCH VỤ",
        "BÊN CUNG ỨNG DỊCH VỤ",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=1,
    )
    add_article(b, 1, "Giá trị hợp đồng")
    subtotal = random_vnd(rng, 60_000_000, 90_000_000)
    vat = subtotal // 10
    total = subtotal + vat
    b.line(
        f"Tạm tính: {vnd_text(subtotal, 'đồng')}\n"
        f"Thuế GTGT 10%: {vnd_text(vat, 'đồng')}\n"
        f"Tổng giá trị hợp đồng (đã bao gồm VAT): {vnd_text(total, 'đồng')}",
        value_field(CONTRACT_VALUE, Decimal(total), vnd_text(total, "đồng")),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(f"Bên thuê đặt cọc {vnd_text(random_vnd(rng, 5_000_000, 9_000_000), 'đồng')} khi ký.")
    add_article(b, 2, "Thanh toán")
    b.line(ADS_PAYMENT, text_field(PAYMENT_TERMS, ADS_PAYMENT))
    add_article(b, 3, "Điều khoản thi hành")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def confidentiality(rng: random.Random) -> Draft:
    """Confidentiality agreement with no value. Traps: law numbers, a term from signing."""
    b = DraftBuilder("confidentiality", Split.TUNING, CONTRACT)
    title = f"{CONFIDENTIAL_TITLE}\n{CONFIDENTIAL_ENGLISH}"
    b.line(title, text_field(TITLE, title))
    number = f"NDA-{rng.choice(CONTRACT_YEARS)}-{rng.randint(1, 9999):04d}"
    b.line(f"Ref.: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(random_date(rng, CONTRACT_YEARS), long_form=True)
    b.line(f"Hôm nay, {signed_text.text}, hai bên gồm:", date_field(SIGNING_DATE, signed_text))
    b.line(
        "Căn cứ Luật Sở hữu trí tuệ số 50/2005/QH11 ngày 29 tháng 11 năm 2005 và Bộ luật Dân sự "
        "năm 2015."
    )
    discloser = corpus.company_name(rng)
    party_block(
        b,
        "Bên A (Bên tiết lộ thông tin):",
        "Bên tiết lộ thông tin",
        discloser,
        fake_tax(rng),
        corpus.address(rng),
        index=0,
    )
    recipient = corpus.company_name(rng)
    tax = fake_tax(rng)
    b.line(
        f'{recipient}, do ông Nguyễn Văn Mẫu, Giám đốc, đại diện (sau đây gọi là "Bên B")',
        text_field(PARTY_ROLE, "Bên B", 1),
        text_field(PARTY_NAME, recipient, 1),
    )
    b.line(f"Mã số thuế: {tax}", text_field(PARTY_TAX_CODE, tax, 1))
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    add_article(b, 1, "Phạm vi bảo mật")
    add_clauses(b, rng, rng.randint(12, 14))
    b.line("Thỏa thuận này có hiệu lực kể từ ngày ký và được giữ bí mật trong suốt thời gian đó.")
    return b.build()


ADVERTISING: Final[Family] = Family("advertising", Split.TUNING, advertising)
CONFIDENTIALITY: Final[Family] = Family("confidentiality", Split.TUNING, confidentiality)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (ADVERTISING, CONFIDENTIALITY)
