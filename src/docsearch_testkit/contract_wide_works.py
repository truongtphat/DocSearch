"""Wide contract families, works and services (M15-T20): processing and security guard.

Written to be read by the reader before its rules were widened (first contact, batch A).
Processing (gia công) has a two-line title with a "(V/v ...)" line, a labelled number and party
blocks with a role heading that holds a letter and a role. Security guard is an agreement
("Thỏa thuận") with numbered parties, a package price and a unit price trap. Traps: law numbers,
a deposit, a licence date, a unit price. Every name, address and tax code is fictional.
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
    words_vnd,
    written_date,
    year_end,
)
from docsearch_testkit.contract_wide_common import (
    amount_fields,
    fake_tax,
    party_block,
    signing_line,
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

PROCESSING_TITLE: Final = "HỢP ĐỒNG KINH TẾ"
PROCESSING_SUBJECT: Final = "(V/v gia công sản phẩm may mặc)"
PROCESSING_PAYMENT: Final = (
    "Bên A thanh toán thành ba đợt:\n"
    "1. Đợt 1: 30% giá trị hợp đồng trong vòng 7 ngày kể từ ngày ký;\n"
    "2. Đợt 2: 40% giá trị hợp đồng khi bên B giao đủ 50% số lượng;\n"
    "3. Đợt 3: 30% còn lại trong vòng 15 ngày kể từ ngày nghiệm thu."
)
SECURITY_TITLE: Final = "THỎA THUẬN CUNG ỨNG DỊCH VỤ BẢO VỆ"


def processing(rng: random.Random) -> Draft:
    """Processing contract. Traps: law numbers, a deposit, a licence date, the VAT note."""
    b = DraftBuilder("processing", Split.TUNING, CONTRACT)
    b.line(PROCESSING_TITLE, text_field(TITLE, PROCESSING_TITLE))
    b.line(PROCESSING_SUBJECT)
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐGC")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Hà Nội, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    b.line(
        "Căn cứ Bộ luật Dân sự năm 2015 và Luật Thương mại năm 2005, hai bên thỏa thuận ký hợp "
        "đồng gia công với các nội dung sau."
    )
    party_block(
        b,
        "BÊN A (BÊN GIAO HÀNG):",
        "BÊN GIAO HÀNG",
        corpus.company_name(rng).upper(),
        fake_tax(rng),
        corpus.address(rng),
        index=0,
    )
    party_block(
        b,
        "BÊN B (BÊN NHẬN GIA CÔNG):",
        "BÊN NHẬN GIA CÔNG",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=1,
        tax_label="Mã số doanh nghiệp",
    )
    add_article(b, 1, "Đối tượng gia công")
    b.line("Bên B gia công sản phẩm theo mẫu và định mức kỹ thuật do bên A cung cấp bằng văn bản.")
    add_article(b, 2, "Giá gia công")
    total = random_vnd(rng, 300_000_000, 900_000_000)
    deposit = random_vnd(rng, 50_000_000, 90_000_000)
    amount = vnd_text(total, "đồng")
    value, currency = amount_fields(Decimal(total), "VND", amount)
    b.line(
        f"Tổng giá trị hợp đồng (đã bao gồm VAT) là {amount} (Bằng chữ: {words_vnd(total)}).",
        value,
        currency,
    )
    b.line(
        f"Bên A ứng trước tiền đặt cọc {vnd_text(deposit, 'đồng')} trong vòng 7 ngày kể từ ngày "
        "ký hợp đồng."
    )
    add_article(b, 3, "Thời gian thực hiện")
    start = signed + timedelta(days=1)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Thời hạn gia công: từ ngày {start_text.text} đến hết ngày {end_text.text}. Giấy chứng "
        f"nhận đăng ký kinh doanh của bên B cấp ngày {written_date(start, long_form=False).text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    add_article(b, 4, "Thanh toán")
    b.line(PROCESSING_PAYMENT, text_field(PAYMENT_TERMS, PROCESSING_PAYMENT))
    add_article(b, 5, "Điều khoản thi hành")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def security(rng: random.Random) -> Draft:
    """Security guard agreement. Traps: a unit price, a licence date, numbered parties."""
    b = DraftBuilder("security", Split.TUNING, CONTRACT)
    b.line(SECURITY_TITLE, text_field(TITLE, SECURITY_TITLE))
    year = rng.choice(CONTRACT_YEARS)
    number = f"{rng.randint(1, 99):02d}-{year}/HĐTV/ABC"
    b.line(f"Số hiệu: {number}", text_field(CONTRACT_NUMBER, number))
    signing_line(b, rng)
    b.line("Hôm nay các bên gồm có:")
    buyer = corpus.company_name(rng)
    b.line(
        f"1. Bên mua: {buyer}",
        text_field(PARTY_ROLE, "Bên mua", 0),
        text_field(PARTY_NAME, buyer, 0),
    )
    b.line(f"Mã số thuế: {fake_tax(rng)}")
    provider = corpus.company_name(rng)
    tax = fake_tax(rng)
    b.line(
        f"2. Bên cung cấp: {provider}",
        text_field(PARTY_ROLE, "Bên cung cấp", 1),
        text_field(PARTY_NAME, provider, 1),
    )
    b.line(f"Mã số thuế: {tax}", text_field(PARTY_TAX_CODE, tax, 1))
    total = random_vnd(rng, 40_000_000, 90_000_000)
    unit = random_vnd(rng, 200_000, 400_000)
    amount = vnd_text(total, "VND")
    b.line(
        f"Giá trọn gói của thỏa thuận: {amount}. Đơn giá: {vnd_text(unit, 'đồng')} cho một ca "
        "trực.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "VND"),
    )
    add_article(b, 1, "Phạm vi dịch vụ")
    add_clauses(b, rng, rng.randint(12, 14))
    b.line(
        "Thời gian thực hiện: 90 ngày kể từ ngày ký.",
        text_field(DURATION, "90 ngày kể từ ngày ký"),
    )
    b.line(
        "Thanh toán: Bên mua thanh toán hằng tháng trong vòng 10 ngày kể từ ngày nhận hóa đơn "
        "hợp lệ.",
        text_field(
            PAYMENT_TERMS,
            "Bên mua thanh toán hằng tháng trong vòng 10 ngày kể từ ngày nhận hóa đơn hợp lệ.",
        ),
    )
    return b.build()


PROCESSING: Final[Family] = Family("processing", Split.TUNING, processing)
SECURITY: Final[Family] = Family("security", Split.TUNING, security)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (PROCESSING, SECURITY)
