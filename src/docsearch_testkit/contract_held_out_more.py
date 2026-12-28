"""Held-out software contracts (M15-T43), written from general knowledge of Vietnamese contracts.

Both have two named parties, numbered articles, a value, payment terms and signatures. One prints
each article in two languages, so its payment and duration passages have truth at index 0 and 1.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_held_out_text import (
    BILINGUAL_CLOSING,
    BILINGUAL_NOTE,
    GENERAL_TOPICS,
    VI_CLOSING,
    VI_NOTE,
    pick_en_topic,
    pick_topics,
)
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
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
BILINGUAL_BASIS: Final = (
    "Căn cứ Luật Công nghệ thông tin số 67/2006/QH11 ngày 29 tháng 6 năm 2006 và nhu cầu của hai "
    "bên. / Pursuant to the Law on Information Technology No. 67/2006/QH11."
)
BILINGUAL_PAYMENT_VI: Final = (
    "Bên B được thanh toán theo ba đợt, mỗi đợt trong vòng ba mươi ngày kể từ ngày nhận đủ hóa đơn "
    "giá trị gia tăng hợp lệ."
)
BILINGUAL_PAYMENT_EN: Final = (
    "Party B shall be paid in three instalments, each within thirty (30) days after receipt of a "
    "valid VAT invoice."
)
BILINGUAL_ROLES: Final = ("ĐẠI DIỆN BÊN A / FOR PARTY A", "ĐẠI DIỆN BÊN B / FOR PARTY B")
DEV_BASIS: Final = (
    "Căn cứ Bộ luật Dân sự số 91/2015/QH13; Luật Sở hữu trí tuệ số 50/2005/QH11 và các văn bản "
    "hướng dẫn; căn cứ nhu cầu quản lý kho của bên A và năng lực phát triển phần mềm của bên B."
)
DEV_PAYMENT: Final = (
    "Bên A thanh toán 30% giá trị hợp đồng khi ký, 50% khi bàn giao bản thử nghiệm và 20% sau khi "
    "nghiệm thu."
)


def bilingual_software(rng: random.Random) -> Draft:
    """Software supply contract in two languages: every article in Vietnamese and in English."""
    b = DraftBuilder("bilingual_software", HELD_OUT, CONTRACT)
    title = "HỢP ĐỒNG CUNG CẤP PHẦN MỀM\nSOFTWARE SUPPLY CONTRACT"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐPM")
    b.line(f"Số / No.: {number}", text_field(CONTRACT_NUMBER, number))
    place = written_date(signed, long_form=False)
    b.line(f"Ngày ký / Date: {place.text}.", date_field(SIGNING_DATE, place))
    b.line(BILINGUAL_BASIS)
    _bilingual_party(b, rng, "BÊN A / PARTY A", 0)
    _bilingual_party(b, rng, "BÊN B / PARTY B", 1)
    _bilingual_articles(b, rng, signed)
    b.line(f"{VI_CLOSING} / {BILINGUAL_CLOSING}")
    signature_block(b, BILINGUAL_ROLES, BILINGUAL_NOTE)
    return b.build()


def _bilingual_party(b: DraftBuilder, rng: random.Random, role: str, index: int) -> None:
    name = corpus.company_name(rng)
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line(f"{role}:", text_field(PARTY_ROLE, role, index))
    b.line(name, text_field(PARTY_NAME, name, index))
    b.line(f"Địa chỉ / Address: {corpus.address(rng)}")
    b.line(f"Mã số thuế / Tax code: {tax}", text_field(PARTY_TAX_CODE, tax, index))
    b.line(f"Đại diện / Represented by: {corpus.person_name(rng)}, Giám đốc / Director.")


def _bilingual_articles(b: DraftBuilder, rng: random.Random, signed: date) -> None:
    _article(b, 1, "Phạm vi cung cấp", "Scope of supply")
    b.line(pick_topics(rng, ("delivery",), 1)[0])
    b.line(pick_en_topic(rng, "delivery"))
    _article(b, 2, "Giá trị hợp đồng", "Contract value")
    _bilingual_value(b, rng)
    b.line("The total contract value is the amount stated in Điều 2 of the Vietnamese text.")
    _article(b, 3, "Thanh toán", "Payment")
    b.line(BILINGUAL_PAYMENT_VI, text_field(PAYMENT_TERMS, BILINGUAL_PAYMENT_VI, 0))
    b.line(BILINGUAL_PAYMENT_EN, text_field(PAYMENT_TERMS, BILINGUAL_PAYMENT_EN, 1))
    _article(b, 4, "Thời gian và bảo hành", "Time and warranty")
    _bilingual_term(b, signed)
    _article(b, 5, "Nghiệm thu", "Acceptance")
    for clause in pick_topics(rng, ("acceptance",), 2):
        b.line(clause)
    b.line(pick_en_topic(rng, "acceptance"))
    _article(b, 6, "Bảo mật", "Confidentiality")
    for clause in pick_topics(rng, ("confidential",), 2):
        b.line(clause)
    b.line(pick_en_topic(rng, "confidential"))
    _article(b, 7, "Giải quyết tranh chấp", "Disputes")
    b.line(pick_topics(rng, ("dispute",), 1)[0])
    b.line(pick_en_topic(rng, "dispute"))
    _article(b, 8, "Điều khoản chung", "General")
    for clause in pick_topics(rng, ("general", "amend"), 6):
        b.line(clause)
    b.line(pick_en_topic(rng, "force"))
    b.line(pick_en_topic(rng, "notice"))


def _article(b: DraftBuilder, number: int, vi_title: str, en_title: str) -> None:
    add_article(b, number, vi_title)
    b.line(f"Article {number}. {en_title}")


def _bilingual_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 700_000_000, 1_500_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}).",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


def _bilingual_term(b: DraftBuilder, signed: date) -> None:
    start = written_date(signed + timedelta(days=45), long_form=False)
    end = written_date(signed + timedelta(days=300), long_form=False)
    b.line(
        f"Thời gian thực hiện từ ngày {start.text} đến ngày {end.text}.",
        date_field(START_DATE, start),
        date_field(END_DATE, end),
    )
    b.line(
        "Thời hạn bảo hành là mười hai (12) tháng kể từ ngày nghiệm thu.",
        text_field(DURATION, "mười hai (12) tháng", 0),
    )
    b.line(
        "Warranty period: twelve (12) months from acceptance.",
        text_field(DURATION, "twelve (12) months from acceptance", 1),
    )


def software_development(rng: random.Random) -> Draft:
    """Software development contract: sentence-case title, a name over two lines, authorisation."""
    b = DraftBuilder("software_development", HELD_OUT, CONTRACT)
    add_national_header(b)
    title = "Hợp đồng phát triển phần mềm quản lý kho"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "PTPM-QLK")
    b.line(f"Số hợp đồng: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Hôm nay, {signed_text.text}, tại Thành phố Ví Dụ, chúng tôi gồm có:",
        date_field(SIGNING_DATE, signed_text),
    )
    b.line(DEV_BASIS)
    _development_parties(b, rng)
    add_article(b, 1, "Nội dung công việc")
    records = pick_topics(rng, ("records",), 1)
    confidential = pick_topics(rng, ("confidential",), 2)
    general = pick_topics(rng, GENERAL_TOPICS, 7)
    b.line(
        "Bên B phát triển các mô-đun nhập kho, xuất kho và kiểm kê theo yêu cầu kỹ thuật trong "
        "phụ lục 1 của hợp đồng."
    )
    b.line(records[0])
    add_article(b, 2, "Giá trị hợp đồng")
    _development_value(b, rng)
    add_article(b, 3, "Thời gian thực hiện")
    start = written_date(signed + timedelta(days=16), long_form=False)
    b.line(
        f"Thời gian thực hiện là chín (09) tháng kể từ ngày ký, bắt đầu từ ngày {start.text}.",
        text_field(DURATION, "chín (09) tháng kể từ ngày ký"),
        date_field(START_DATE, start),
    )
    add_article(b, 4, "Thanh toán")
    b.line(DEV_PAYMENT, text_field(PAYMENT_TERMS, DEV_PAYMENT))
    add_article(b, 5, "Bảo mật và sở hữu trí tuệ")
    b.line(confidential[0])
    b.line(confidential[1])
    add_article(b, 6, "Điều khoản chung")
    for clause in general:
        b.line(clause)
    b.line(VI_CLOSING)
    signature_block(b, ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B (THEO ỦY QUYỀN)"), VI_NOTE)
    return b.build()


def _two_lines(name: str) -> str:
    """A company name over two lines: the first two words, then the rest (a hard break)."""
    words = name.split(" ")
    return " ".join(words[:2]) + "\n" + " ".join(words[2:])


def _development_parties(b: DraftBuilder, rng: random.Random) -> None:
    owner = _two_lines(corpus.company_name(rng))
    party_block(
        b,
        "BÊN GIAO VIỆC (BÊN A)",
        owner,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=0,
        truth_role="BÊN GIAO VIỆC",
        representative=corpus.person_name(rng),
    )
    provider = corpus.company_name(rng)
    while provider == owner.replace("\n", " "):
        provider = corpus.company_name(rng)
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("BÊN NHẬN VIỆC (BÊN B):", text_field(PARTY_ROLE, "BÊN NHẬN VIỆC", 1))
    b.line(provider, text_field(PARTY_NAME, provider, 1))
    b.line(f"Địa chỉ: {corpus.address(rng)}.")
    b.line(f"Mã số thuế: {tax}", text_field(PARTY_TAX_CODE, tax, 1))
    b.line(
        f"Đại diện: {corpus.person_name(rng)}, theo Giấy ủy quyền số 05/GUQ-2026 ngày 02 tháng 1 "
        "năm 2026 của người đại diện theo pháp luật."
    )


def _development_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 600_000_000, 900_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}), đã bao gồm thuế giá trị "
        "gia tăng 10%.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


MORE_CONTRACTS: Final[tuple[Family, ...]] = (
    Family("bilingual_software", HELD_OUT, bilingual_software),
    Family("software_development", HELD_OUT, software_development),
)
