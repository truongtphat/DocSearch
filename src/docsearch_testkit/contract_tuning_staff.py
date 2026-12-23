"""Staff families of the synthetic contracts (M15-T02): labour contract and appendix.

Kept apart from ``contract_tuning`` to keep both modules short; both are tuning families. The
labour contract has a worker with no tax code and no contract value, and its payment passage sits
on page 2. The appendix names the main contract in the field ``appendix_of``.
"""

from __future__ import annotations

import random
from datetime import date
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CLOSING,
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    add_article,
    add_clauses,
    contract_number,
    date_field,
    pick_clauses,
    random_date,
    random_vnd,
    text_field,
    vnd_text,
    written_date,
    year_end,
)
from docsearch_testkit.field_truth import (
    APPENDIX_OF,
    CONTRACT_NUMBER,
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

LABOUR_PAYMENT: Final = (
    "Tiền lương được trả vào ngày cuối cùng của mỗi tháng bằng hình thức chuyển khoản cho người "
    "lao động."
)
APPENDIX_ITEMS: Final = (
    "Bộ van điều khiển công nghiệp",
    "Máy bơm ly tâm loại nhỏ",
    "Tủ điện điều khiển tự động",
    "Ống thép đúc đường kính trung bình",
)


def labour(rng: random.Random) -> Draft:
    """Labour contract. Traps: a worker with no tax code; no contract value; payment on page 2."""
    b = DraftBuilder("labour", Split.TUNING, CONTRACT)
    title = "HỢP ĐỒNG LAO ĐỘNG"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐLĐ-VD")
    b.line(f"Số HĐLĐ: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Hợp đồng được ký kết {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    employer = corpus.company_name(rng)
    employer_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line(
        f"Người sử dụng lao động: {employer}. Mã số thuế: {employer_tax}.",
        text_field(PARTY_ROLE, "Người sử dụng lao động", 0),
        text_field(PARTY_NAME, employer, 0),
        text_field(PARTY_TAX_CODE, employer_tax, 0),
    )
    worker = corpus.person_name(rng)
    b.line(
        f"Người lao động: {worker}. Mã số thuế: không có.",
        text_field(PARTY_ROLE, "Người lao động", 1),
        text_field(PARTY_NAME, worker, 1),
    )
    b.line(
        "Vị trí công việc: nhân viên vận hành dây chuyền sản xuất, làm việc theo ca tại địa "
        "điểm của người sử dụng lao động."
    )
    add_article(b, 3, "Thời gian làm việc")
    start = date(signed.year + 1, 2, 1)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Thời hạn: từ ngày {start_text.text} đến ngày {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    clauses = pick_clauses(rng, 13)
    for clause in clauses[:5]:
        b.line(clause)
    add_article(b, 4, "Đơn giá và bảng chấm công")
    b.line(
        "Tiền lương được trả theo đơn giá sản phẩm ghi trong bảng chấm công hằng tháng, không ghi "
        "số tiền cố định trong hợp đồng này."
    )
    add_article(b, 5, "TRẢ LƯƠNG")
    b.line(LABOUR_PAYMENT, text_field(PAYMENT_TERMS, LABOUR_PAYMENT))
    add_article(b, 6, "Điều khoản khác")
    for clause in clauses[5:]:
        b.line(clause)
    b.line(CLOSING)
    return b.build()


def appendix(rng: random.Random) -> Draft:
    """Appendix to a sale contract. The field appendix_of holds the number of the main one."""
    b = DraftBuilder("appendix", Split.TUNING, CONTRACT)
    title = "PHỤ LỤC SỐ 02 - BẢNG KÊ HÀNG HÓA BỔ SUNG"
    b.line(title, text_field(TITLE, title))
    main_number = contract_number(rng, 2026, "HĐMB-SM")
    b.line(
        "Phụ lục này là một phần không tách rời của hợp đồng số "
        f"{main_number}, được bổ sung theo thỏa thuận của các bên.",
        text_field(APPENDIX_OF, main_number),
    )
    signed_text = written_date(random_date(rng, CONTRACT_YEARS), long_form=True)
    b.line(f"Thành phố Ví Dụ, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    b.line("Các bên thống nhất bổ sung danh mục hàng hóa sau vào hợp đồng chính:")
    for position, item in enumerate(rng.sample(APPENDIX_ITEMS, 3), start=1):
        quantity = rng.randint(5, 80)
        price = random_vnd(rng, 500_000, 9_000_000)
        b.line(f"{position}. {item}: số lượng {quantity} chiếc, đơn giá {vnd_text(price, 'đồng')}.")
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()
