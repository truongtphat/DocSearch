"""Tie families of the gate set (M15-T21, rewritten in M15-T43): a joint business agreement and an
amendment.

Names and tax codes come from ``corpus``; every sentence is written for this project.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_gate_clauses import pick_topics
from docsearch_testkit.contract_gate_text import GATE_CLOSING_VI
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    add_article,
    add_national_header,
    contract_number,
    date_field,
    party_block,
    random_date,
    random_vnd,
    signature_block,
    text_field,
    value_field,
    vnd_text,
    written_date,
)
from docsearch_testkit.field_truth import (
    APPENDIX_OF,
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
    Split,
)

PARTNERSHIP_PAYMENT: Final = (
    "Lợi nhuận được chia mỗi quý một lần, chậm nhất vào ngày 15 của tháng đầu quý sau, sau khi có "
    "báo cáo tài chính đã được đối chiếu nội bộ."
)
AMENDMENT_PAYMENT: Final = (
    "Bên A thanh toán đợt cuối trong vòng 45 ngày kể từ ngày bên B xuất hóa đơn hợp lệ; các điều "
    "khoản thanh toán khác giữ nguyên như hợp đồng chính."
)
PARTNERSHIP_SIGN_ROLES: Final = ("ĐẠI DIỆN BÊN THỨ NHẤT", "ĐẠI DIỆN BÊN THỨ HAI")
AMENDMENT_SIGN_ROLES: Final = ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B")
SIGN_NOTE: Final = "(Ký và ghi rõ họ tên)"


def partnership(rng: random.Random) -> Draft:
    """Joint business agreement: label lists for the parties, no value, no end date."""
    b = DraftBuilder("gt_partnership", Split.GATE, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HTKD")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    title = "HỢP ĐỒNG HỢP TÁC\nKINH DOANH"
    b.line(title, text_field(TITLE, title))
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Hôm nay, {signed_text.text}, tại Thành phố Ví Dụ, các bên gồm có:",
        date_field(SIGNING_DATE, signed_text),
    )
    b.line(
        "Căn cứ Luật Doanh nghiệp số 59/2020/QH14 ngày 17 tháng 6 năm 2020 và giấy phép kinh "
        "doanh số 00/GP-TEST cấp ngày 02/02/2021 của bên thứ nhất."
    )
    first = _first_party(b, rng)
    _second_party(b, rng, first)
    add_article(b, 1, "Mục đích hợp tác")
    b.line(
        "Các bên cùng góp vốn, nhân lực và kinh nghiệm để khai thác một dự án kinh doanh chung, "
        "không thành lập pháp nhân mới."
    )
    add_article(b, 2, "Góp vốn và phân chia kết quả")
    b.line(
        "Các bên không ghi giá trị cố định của hợp đồng; kết quả kinh doanh được chia theo tỷ lệ "
        "60% cho bên thứ nhất và 40% cho bên thứ hai."
    )
    b.line(
        f"Phân chia lợi nhuận: {PARTNERSHIP_PAYMENT}",
        text_field(PAYMENT_TERMS, PARTNERSHIP_PAYMENT),
    )
    add_article(b, 3, "Thời hạn hợp tác")
    start_text = written_date(signed + timedelta(days=11), long_form=False)
    b.line(
        f"Thời điểm bắt đầu hợp tác là ngày {start_text.text}, sau khi các bên hoàn tất thủ tục "
        "góp vốn.",
        date_field(START_DATE, start_text),
    )
    b.line(
        "Hợp đồng không xác định thời hạn; mỗi bên có thể chấm dứt bằng văn bản trước ba mươi ngày."
    )
    obligations = pick_topics(rng, ("records", "confidential"), 4)
    general = pick_topics(rng, ("general", "notice", "amend"), 5)
    add_article(b, 4, "Quyền và nghĩa vụ các bên")
    for clause in obligations:
        b.line(clause)
    add_article(b, 5, "Điều khoản chung")
    for clause in general:
        b.line(clause)
    b.line(GATE_CLOSING_VI)
    signature_block(b, PARTNERSHIP_SIGN_ROLES, SIGN_NOTE)
    return b.build()


def _first_party(b: DraftBuilder, rng: random.Random) -> str:
    name = corpus.company_name(rng)
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("Vai trò : Bên thứ nhất", text_field(PARTY_ROLE, "Bên thứ nhất", 0))
    b.line(f"Tên đơn vị : {name}", text_field(PARTY_NAME, name, 0))
    b.line(f"Mã số thuế : {tax}", text_field(PARTY_TAX_CODE, tax, 0))
    b.line(f"Địa chỉ : {corpus.address(rng)}")
    b.line(
        f"Người đại diện : {corpus.person_name(rng)}, CCCD số 000000000012, cấp ngày "
        "10 tháng 01 năm 2020."
    )
    return name


def _second_party(b: DraftBuilder, rng: random.Random, first: str) -> None:
    name = corpus.company_name(rng)
    while name == first:
        name = corpus.company_name(rng)
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("Vai trò : Bên thứ hai", text_field(PARTY_ROLE, "Bên thứ hai", 1))
    b.line(f"Tên đơn vị : {name}", text_field(PARTY_NAME, name, 1))
    b.line(f"Địa chỉ : {corpus.address(rng)}")
    b.line(f"Mã số thuế : {tax}", text_field(PARTY_TAX_CODE, tax, 1))
    b.line(
        f"Người đại diện : {corpus.person_name(rng)}. Giấy chứng nhận đăng ký hoạt động số "
        "00/GCN-TEST ngày 15 tháng 3 năm 2018."
    )


def amendment(rng: random.Random) -> Draft:
    """Appendix that amends a main contract: value only in article 1, signatures at the end."""
    b = DraftBuilder("gt_amendment", Split.GATE, CONTRACT)
    title = "PHỤ LỤC ĐIỀU CHỈNH HỢP ĐỒNG"
    b.line(title, text_field(TITLE, title))
    number = contract_number(rng, 2026, "PLĐC")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    main_number = contract_number(rng, 2025, "HĐMB-TNX")
    b.line(
        f"Phụ lục này điều chỉnh Hợp đồng số {main_number} ngày 18 tháng 12 năm 2025 giữa các bên.",
        text_field(APPENDIX_OF, main_number),
    )
    b.line(
        "Căn cứ Báo giá số 45/BG-2026 ngày 02/03/2026 do bên B gửi, hai bên thống nhất điều chỉnh "
        "như sau:"
    )
    _amendment_parties(b, rng)
    signed = random_date(rng, CONTRACT_YEARS)
    _amendment_articles(b, rng, signed)
    signed_text = written_date(signed, long_form=False)
    b.line(f"Thành phố Ví Dụ, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    signature_block(b, AMENDMENT_SIGN_ROLES, SIGN_NOTE)
    return b.build()


def _amendment_parties(b: DraftBuilder, rng: random.Random) -> None:
    giver = corpus.company_name(rng)
    receiver = corpus.company_name(rng)
    while receiver == giver:
        receiver = corpus.company_name(rng)
    party_block(
        b,
        "BÊN A (BÊN GIAO)",
        giver,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=0,
        truth_role="BÊN GIAO",
        representative=corpus.person_name(rng),
    )
    party_block(
        b,
        "BÊN B (BÊN NHẬN)",
        receiver,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=1,
        truth_role="BÊN NHẬN",
        representative=corpus.person_name(rng),
    )


def _amendment_articles(b: DraftBuilder, rng: random.Random, signed: date) -> None:
    add_article(b, 1, "Điều chỉnh giá trị và hiệu lực")
    total = random_vnd(rng, 1_500_000_000, 3_000_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Giá trị hợp đồng sau khi điều chỉnh là {amount}, thay thế giá trị đã ghi trong hợp đồng "
        "chính.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    start = written_date(signed + timedelta(days=30), long_form=False)
    b.line(f"Phụ lục có hiệu lực từ ngày {start.text}.", date_field(START_DATE, start))
    add_article(b, 2, "Thanh toán")
    b.line(AMENDMENT_PAYMENT, text_field(PAYMENT_TERMS, AMENDMENT_PAYMENT))
    add_article(b, 3, "Hiệu lực và xử lý mâu thuẫn")
    for clause in pick_topics(rng, ("amend", "dispute", "general", "force", "notice"), 9):
        b.line(clause)
    b.line(GATE_CLOSING_VI)
