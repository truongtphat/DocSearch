"""Wide contract families, building and frameworks (M15-T20, batch B): construction and framework.

Construction has a two-line capitals title, a number under the title ("Hợp đồng số:"), a short
date, parties whose heading is "Bên A (Bên giao thầu):" with labels written with a space before
the colon ("Mã số thuế :"), a provisional value with a VAT remark, a duration line and lettered
payment items. Framework ("nguyên tắc") has an English second title line, "No.:" numbering, a
signing "signed on", a unit price that is no value, and no contract value at all. Traps: a
building permit with a date, a deposit, a unit price. Every name, address and code is fictional.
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
    WrittenDate,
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
from docsearch_testkit.contract_wide_common import fake_tax, party_block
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

CONSTRUCTION_TITLE: Final = "HỢP ĐỒNG THI CÔNG XÂY DỰNG\nCÔNG TRÌNH NHÀ XƯỞNG DEMO"
CONSTRUCTION_PAYMENT: Final = (
    "a) Tạm ứng 30% giá trị hợp đồng sau khi ký và nhận bảo lãnh tạm ứng;\n"
    "b) Thanh toán theo khối lượng hoàn thành, mỗi tháng một lần;\n"
    "c) Thanh toán 5% giá trị còn lại sau khi quyết toán được duyệt."
)
FRAMEWORK_TITLE: Final = "HỢP ĐỒNG NGUYÊN TẮC\nFRAMEWORK AGREEMENT"
FRAMEWORK_PAYMENT: Final = "Per purchase order, net 30 days after the goods are received."


def construction(rng: random.Random) -> Draft:
    """Construction contract. Traps: a permit date, a deposit, a representative line."""
    b = DraftBuilder("construction", Split.TUNING, CONTRACT)
    b.line(CONSTRUCTION_TITLE, text_field(TITLE, CONSTRUCTION_TITLE))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐXD")
    b.line(f"Hợp đồng số: {number}", text_field(CONTRACT_NUMBER, number))
    short = written_date(signed, long_form=False)
    b.line(
        f"Hôm nay, ngày {short.text}, tại Thành phố Ví Dụ, các bên gồm:",
        date_field(SIGNING_DATE, short),
    )
    b.line("Căn cứ Giấy phép xây dựng số 123/GPXD ngày 12/01/2025 do cơ quan có thẩm quyền cấp.")
    party_block(
        b,
        "Bên A (Bên giao thầu):",
        "Bên giao thầu",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=0,
        tax_label="Mã số thuế :",
    )
    party_block(
        b,
        "Bên B (Bên nhận thầu):",
        "Bên nhận thầu",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=1,
        tax_label="Mã số thuế :",
    )
    b.line(f"Đại diện bên B: {corpus.person_name(rng)}. Chức vụ: Giám đốc.")
    add_article(b, 1, "Nội dung công việc")
    b.line("Bên B thi công công trình theo bản vẽ thiết kế đã được bên A phê duyệt.")
    add_article(b, 2, "Giá trị hợp đồng")
    value = random_vnd(rng, 900_000_000, 1_500_000_000)
    amount = vnd_text(value, "đồng")
    b.line(
        f"Giá trị hợp đồng tạm tính: {amount} (đã bao gồm thuế GTGT). Chi phí giám sát "
        f"{vnd_text(random_vnd(rng, 20_000_000, 30_000_000), 'đồng')} do bên A chi trả.",
        value_field(CONTRACT_VALUE, Decimal(value), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    add_article(b, 3, "Thời hạn thi công")
    b.line("Thời hạn: 6 tháng.", text_field(DURATION, "6 tháng"))
    b.line("Ngày khởi công dự kiến: 10/04/2026.")
    add_article(b, 4, "Phương thức thanh toán")
    b.line(CONSTRUCTION_PAYMENT, text_field(PAYMENT_TERMS, CONSTRUCTION_PAYMENT))
    add_article(b, 5, "Điều khoản chung")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def framework(rng: random.Random) -> Draft:
    """Framework agreement with no contract value. Traps: a unit price, a term in months."""
    b = DraftBuilder("framework", Split.TUNING, CONTRACT)
    b.line(FRAMEWORK_TITLE, text_field(TITLE, FRAMEWORK_TITLE))
    number = f"FA-{rng.choice(CONTRACT_YEARS) % 100}-{rng.randint(1, 999):03d}"
    b.line(f"No.: {number}", text_field(CONTRACT_NUMBER, number))
    signed = random_date(rng, CONTRACT_YEARS)
    en = WrittenDate(signed, f"{signed.day} {_MONTH_EN[signed.month - 1]} {signed.year}")
    b.line(
        f"This agreement is signed on {en.text} by the parties below.",
        date_field(SIGNING_DATE, en),
    )
    b.line("Bên A:", text_field(PARTY_ROLE, "Bên A", 0))
    buyer = corpus.company_name(rng)
    b.line(buyer, text_field(PARTY_NAME, buyer, 0))
    b.line(f"Mã số thuế: {fake_tax(rng)}")
    b.line("Bên B:", text_field(PARTY_ROLE, "Bên B", 1))
    seller = corpus.company_name(rng)
    tax = fake_tax(rng)
    b.line(seller, text_field(PARTY_NAME, seller, 1))
    b.line(f"Mã số thuế: {tax}", text_field(PARTY_TAX_CODE, tax, 1))
    add_article(b, 1, "Phạm vi khung")
    b.line("Các bên thỏa thuận khung về cung cấp hàng hóa, giá cụ thể theo từng đơn đặt hàng.")
    add_article(b, 2, "Đơn giá tham khảo")
    b.line(
        f"Đơn giá tham khảo: {vnd_text(random_vnd(rng, 300_000, 400_000), 'đồng')}/tấn; "
        "đơn giá này không phải là giá trị hợp đồng."
    )
    add_article(b, 3, "Thời hạn hiệu lực")
    months = rng.choice((12, 24, 36))
    b.line(
        f"Thời hạn hiệu lực: {months} tháng kể từ ngày ký.",
        text_field(DURATION, f"{months} tháng kể từ ngày ký"),
    )
    b.line(f"Payment terms: {FRAMEWORK_PAYMENT}", text_field(PAYMENT_TERMS, FRAMEWORK_PAYMENT))
    add_article(b, 4, "Điều khoản chung")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


_MONTH_EN: Final[tuple[str, ...]] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


CONSTRUCTION: Final[Family] = Family("construction", Split.TUNING, construction)
FRAMEWORK: Final[Family] = Family("framework", Split.TUNING, framework)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (CONSTRUCTION, FRAMEWORK)
