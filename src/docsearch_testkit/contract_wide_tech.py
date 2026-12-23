"""Wide contract family, software (M15-T20, batch C): a software licence contract.

Written after the batch B first contact, in a layout the earlier families do not use: a one-line
Vietnamese title, a "Contract No.:" number under it, a "Được ký kết ngày" signing line, parties
whose heading is "Bên cấp quyền:" and "Bên sử dụng quyền (Bên B):" with "MST" as the tax label,
a provisional value label, a term written as "Thời hạn:", and an article of numbered items for
payment. Traps: a copyright certificate date, a yearly maintenance fee, a unit price per seat.
Every name, address and tax code is fictional.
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
    DURATION,
    PAYMENT_TERMS,
    SIGNING_DATE,
    TITLE,
    Split,
)

SOFTWARE_TITLE: Final = "HỢP ĐỒNG CẤP QUYỀN SỬ DỤNG PHẦN MỀM"
SOFTWARE_PAYMENT: Final = (
    "1. Đợt 1: 40% giá trị hợp đồng trong vòng 7 ngày kể từ ngày ký;\n"
    "2. Đợt 2: 40% giá trị hợp đồng khi bàn giao phần mềm và mã kích hoạt;\n"
    "3. Đợt 3: 20% còn lại sau khi nghiệm thu hoàn tất."
)


def software(rng: random.Random) -> Draft:
    """Software licence. Traps: a copyright certificate, a yearly fee, a unit price per seat."""
    b = DraftBuilder("software", Split.TUNING, CONTRACT)
    b.line(SOFTWARE_TITLE, text_field(TITLE, SOFTWARE_TITLE))
    number = f"SW-{rng.choice(CONTRACT_YEARS) % 100}-{rng.randint(1, 9999):04d}"
    b.line(f"Contract No.: {number}", text_field(CONTRACT_NUMBER, number))
    signed = random_date(rng, CONTRACT_YEARS)
    signed_text = written_date(signed, long_form=False)
    b.line(
        f"Được ký kết ngày {signed_text.text} giữa các bên dưới đây.",
        date_field(SIGNING_DATE, signed_text),
    )
    party_block(
        b,
        "Bên cấp quyền:",
        "Bên cấp quyền",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=0,
        tax_label="MST",
    )
    party_block(
        b,
        "Bên sử dụng quyền (Bên B):",
        "Bên sử dụng quyền",
        corpus.company_name(rng),
        fake_tax(rng),
        corpus.address(rng),
        index=1,
        tax_label="MST",
    )
    add_article(b, 1, "Phạm vi cấp quyền")
    b.line("Bên cấp quyền cấp cho bên B quyền sử dụng phần mềm trên một máy chủ đã đăng ký.")
    add_article(b, 2, "Giá trị hợp đồng")
    total = random_vnd(rng, 50_000_000, 80_000_000)
    amount = vnd_text(total, "VND")
    b.line(
        f"Giá trị hợp đồng tạm tính: {amount} (sáu mươi triệu đồng). Phí duy trì hằng năm "
        f"{vnd_text(random_vnd(rng, 4_000_000, 6_000_000), 'VND')}; đơn giá mỗi chỗ ngồi "
        f"{vnd_text(random_vnd(rng, 300_000, 500_000), 'đồng')}.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "VND"),
    )
    add_article(b, 3, "Thời hạn cấp quyền")
    months = rng.choice((12, 24, 36))
    b.line(
        f"Thời hạn: {months} tháng kể từ ngày ký. Giấy chứng nhận bản quyền số 15 cấp ngày "
        "10/11/2022 là căn cứ của hợp đồng.",
        text_field(DURATION, f"{months} tháng kể từ ngày ký"),
    )
    add_article(b, 4, "Phương thức thanh toán")
    b.line(SOFTWARE_PAYMENT, text_field(PAYMENT_TERMS, SOFTWARE_PAYMENT))
    add_article(b, 5, "Điều khoản thi hành")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


SOFTWARE: Final[Family] = Family("software", Split.TUNING, software)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (SOFTWARE,)
