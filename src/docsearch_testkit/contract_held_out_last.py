"""Held-out service and rental contracts (M15-T43), written from general knowledge of Vietnamese
contracts. Their numbers, dates and amounts are drawn from the seeded generator, never fixed.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_held_out_text import VI_CLOSING, VI_NOTE, pick_topics
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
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
    words_vnd,
    written_date,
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
CONSULT_PAYMENT: Final = (
    "Sau mỗi giai đoạn, bên A thanh toán trong vòng hai mươi (20) ngày kể từ ngày nhận báo cáo tư "
    "vấn của giai đoạn đó."
)
RENTAL_BASIS: Final[tuple[str, ...]] = (
    "Căn cứ Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015;",
    "Căn cứ Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005;",
    "Căn cứ nhu cầu thuê máy móc của bên thuê và khả năng cho thuê của bên cho thuê.",
)
RENTAL_PAYMENT: Final = (
    "Bên thuê thanh toán tiền thuê vào ngày 05 hằng tháng, bằng chuyển khoản vào tài khoản của bên "
    "cho thuê đã thông báo bằng văn bản."
)
RENTAL_ITEMS: Final[tuple[str, ...]] = (
    "a) Máy ép thủy lực tải trọng bốn mươi tấn, kèm bộ khuôn đi kèm;",
    "b) Máy phát điện diesel công suất sáu mươi kVA;",
    "c) Xe nâng hàng bốn bánh chạy điện, nâng tối đa hai tấn.",
)


def project_consulting(rng: random.Random) -> Draft:
    """Consultancy for project management: no header, capitals in the articles, inline terms."""
    b = DraftBuilder("project_consulting", HELD_OUT, CONTRACT)
    title = "HỢP ĐỒNG TƯ VẤN QUẢN LÝ DỰ ÁN"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐTV-QLDA")
    place = written_date(signed, long_form=False)
    b.line(
        f"Số {number}, lập tại Thành phố Ví Dụ, ngày {place.text}.",
        text_field(CONTRACT_NUMBER, number),
        date_field(SIGNING_DATE, place),
    )
    b.line("Căn cứ nhu cầu tư vấn của bên A.")
    _consulting_parties(b, rng)
    scope = pick_topics(rng, ("records",), 2)
    duties = pick_topics(rng, ("confidential", "notice"), 3)
    general = pick_topics(rng, ("general", "dispute", "force"), 4)
    _upper_article(b, 1, "Phạm vi tư vấn")
    b.line(scope[0])
    b.line(scope[1])
    _upper_article(b, 2, "Giá trị hợp đồng")
    _consulting_value(b, rng)
    _upper_article(b, 3, "Thời gian và thanh toán")
    _consulting_term(b, signed)
    b.line(CONSULT_PAYMENT, text_field(PAYMENT_TERMS, CONSULT_PAYMENT))
    _upper_article(b, 4, "Trách nhiệm các bên")
    for clause in duties:
        b.line(clause)
    _upper_article(b, 5, "Điều khoản chung")
    for clause in general:
        b.line(clause)
    b.line(VI_CLOSING)
    signature_block(b, ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B"), VI_NOTE)
    return b.build()


def _upper_article(b: DraftBuilder, number: int, title: str) -> None:
    b.line(f"ĐIỀU {number}. {title.upper()}")


def _consulting_parties(b: DraftBuilder, rng: random.Random) -> None:
    owner = corpus.company_name(rng)
    consultant = corpus.company_name(rng)
    while consultant == owner:
        consultant = corpus.company_name(rng)
    party_block(
        b,
        "CHỦ ĐẦU TƯ (BÊN A)",
        owner,
        corpus.fake_mst(rng),
        corpus.address(rng),
        index=0,
        truth_role="CHỦ ĐẦU TƯ",
        tax_first=True,
        representative=corpus.person_name(rng),
    )
    party_block(
        b,
        "ĐƠN VỊ TƯ VẤN (BÊN B)",
        consultant,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=1,
        truth_role="ĐƠN VỊ TƯ VẤN",
        representative=corpus.person_name(rng),
    )


def _consulting_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 400_000_000, 600_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Bên A trả cho bên B tổng số tiền {amount} (đã bao gồm thuế GTGT 8%) cho toàn bộ "
        "công việc "
        "tư vấn.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


def _consulting_term(b: DraftBuilder, signed: date) -> None:
    start = signed + timedelta(days=30)
    end = start + timedelta(days=182)
    start_text = written_date(start, long_form=True)
    end_text = written_date(end, long_form=True)
    b.line(
        f"Thời gian tư vấn là sáu (06) tháng, từ {start_text.text} đến {end_text.text}.",
        text_field(DURATION, "sáu (06) tháng"),
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )


def machine_rental(rng: random.Random) -> Draft:
    """Rental of machinery: a national header, three legal-basis lines, three pages of articles."""
    b = DraftBuilder("machine_rental", HELD_OUT, CONTRACT)
    add_national_header(b)
    for line in RENTAL_BASIS:
        b.line(line)
    title = "HỢP ĐỒNG THUÊ MÁY MÓC, THIẾT BỊ"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐTMTB")
    b.line(f"Số hiệu hợp đồng: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Hôm nay, {signed_text.text}, tại trụ sở bên cho thuê, hai bên thống nhất ký hợp đồng "
        "này.",
        date_field(SIGNING_DATE, signed_text),
    )
    _rental_parties(b, rng)
    _rental_articles(b, rng, signed)
    b.line(VI_CLOSING)
    signature_block(b, ("ĐẠI DIỆN BÊN CHO THUÊ", "ĐẠI DIỆN BÊN THUÊ"), VI_NOTE)
    return b.build()


def _rental_parties(b: DraftBuilder, rng: random.Random) -> None:
    lessor = corpus.company_name(rng)
    lessor_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("BÊN CHO THUÊ:", text_field(PARTY_ROLE, "BÊN CHO THUÊ", 0))
    b.line(lessor, text_field(PARTY_NAME, lessor, 0))
    b.line(f"Mã số thuế: {lessor_tax}.", text_field(PARTY_TAX_CODE, lessor_tax, 0))
    b.line(f"Địa chỉ: {corpus.address(rng)}.")
    b.line(f"Người đại diện: {corpus.person_name(rng)}, chức vụ Giám đốc.")
    lessee = corpus.company_name(rng)
    while lessee == lessor:
        lessee = corpus.company_name(rng)
    lessee_tax = corpus.fake_mst(rng)
    b.line(
        f"Bên thuê (Bên B): {lessee}, mã số thuế {lessee_tax}, địa chỉ {corpus.address(rng)}, "
        f"đại diện bởi {corpus.person_name(rng)}.",
        text_field(PARTY_ROLE, "Bên thuê", 1),
        text_field(PARTY_NAME, lessee, 1),
        text_field(PARTY_TAX_CODE, lessee_tax, 1),
    )


def _rental_articles(b: DraftBuilder, rng: random.Random, signed: date) -> None:
    handover = pick_topics(rng, ("acceptance", "warranty"), 4)
    lessee_duties = pick_topics(rng, ("lease", "records"), 4)
    ending = pick_topics(rng, ("termination",), 3)
    safety = pick_topics(rng, ("insurance", "safety"), 4)
    general = pick_topics(rng, ("general", "dispute", "force"), 5)
    _numbered(b, 1, "Máy móc, thiết bị cho thuê")
    b.line("Bên cho thuê cho bên thuê sử dụng các máy móc, thiết bị sau đây:")
    for item in RENTAL_ITEMS:
        b.line(item)
    _numbered(b, 2, "Thời hạn thuê")
    _rental_term(b, signed)
    _numbered(b, 3, "Giá thuê và giá trị hợp đồng")
    _rental_value(b, rng)
    _numbered(b, 4, "Thanh toán")
    b.line(RENTAL_PAYMENT, text_field(PAYMENT_TERMS, RENTAL_PAYMENT))
    _numbered(b, 5, "Bàn giao và bảo dưỡng")
    for clause in handover:
        b.line(clause)
    _numbered(b, 6, "Quyền và nghĩa vụ các bên")
    for clause in lessee_duties:
        b.line(clause)
    _numbered(b, 7, "Chấm dứt hợp đồng")
    for clause in ending:
        b.line(clause)
    b.line("Bên nào đơn phương chấm dứt hợp đồng phải thông báo trước ba mươi ngày bằng văn bản.")
    _numbered(b, 8, "Bảo hiểm và an toàn lao động")
    for clause in safety:
        b.line(clause)
    _numbered(b, 9, "Điều khoản chung")
    for clause in general:
        b.line(clause)


def _numbered(b: DraftBuilder, number: int, title: str) -> None:
    b.line(f"Điều {number}. {title}")


def _rental_term(b: DraftBuilder, signed: date) -> None:
    start = date(signed.year + 1, 4, 1)
    end = date(signed.year + 2, 3, 31)
    start_text = written_date(start, long_form=True)
    end_text = written_date(end, long_form=True)
    b.line(
        f"Thời hạn thuê là mười hai (12) tháng, bắt đầu từ {start_text.text} và kết thúc vào "
        f"{end_text.text}.",
        text_field(DURATION, "mười hai (12) tháng"),
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )


def _rental_value(b: DraftBuilder, rng: random.Random) -> None:
    monthly = random_vnd(rng, 25_000_000, 35_000_000)
    total = monthly * 12
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}), chưa bao gồm thuế giá "
        f"trị gia tăng; tiền thuê tạm tính {vnd_text(monthly, 'đồng')} mỗi tháng và tiền đặt cọc "
        "là 60.000.000 đồng.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


LAST_CONTRACTS: Final[tuple[Family, ...]] = (
    Family("project_consulting", HELD_OUT, project_consulting),
    Family("machine_rental", HELD_OUT, machine_rental),
)
