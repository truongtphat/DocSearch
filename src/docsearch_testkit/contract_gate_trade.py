"""Trade families of the gate set (M15-T21, rewritten in M15-T43): two trade contracts.

The subcontract family is in ``contract_gate_subcontract``. Names and tax codes come from
``corpus``; every sentence is written for this project.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_gate_clauses import GENERAL_TOPICS, pick_en_topic, pick_topics
from docsearch_testkit.contract_gate_text import (
    GATE_CLOSING_EN,
    GATE_CLOSING_VI,
    english_date,
)
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    add_article,
    contract_number,
    date_field,
    party_block,
    random_date,
    random_vnd,
    signature_block,
    text_field,
    usd_text,
    value_field,
    vnd_text,
    words_vnd,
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

AGENCY_BASIS: Final = (
    "Căn cứ Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005 và Bộ luật Dân sự, các bên "
    "thỏa thuận ký hợp đồng đại lý với các điều khoản sau đây."
)
AGENCY_PAYMENT: Final = (
    "Bên giao trả hoa hồng hằng tháng, trong vòng mười ngày kể từ ngày nhận bảng kê doanh số đã "
    "được hai bên ký xác nhận."
)
AGENCY_SIGN_ROLES: Final = ("ĐẠI DIỆN BÊN GIAO ĐẠI LÝ", "ĐẠI DIỆN BÊN ĐẠI LÝ")
VI_SIGN_NOTE: Final = "(Ký và ghi rõ họ tên)"
EN_SIGN_NOTE: Final = "(Signature and full name)"
DISTRIBUTION_PAYMENT: Final = (
    "The Distributor shall pay each invoice within thirty (30) days after receipt of a valid VAT "
    "invoice."
)
USD_TERMS: Final[tuple[tuple[Decimal, str], ...]] = (
    (Decimal("85000.00"), "Eighty-five thousand"),
    (Decimal("62500.00"), "Sixty-two thousand five hundred"),
    (Decimal("120000.00"), "One hundred twenty thousand"),
)


def agency(rng: random.Random) -> Draft:
    """Agency agreement: bilingual title, numbered articles, a commission, a penalty, a term."""
    b = DraftBuilder("gt_agency", Split.GATE, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐĐL")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    title = "HỢP ĐỒNG ĐẠI LÝ\nAGENCY AGREEMENT"
    b.line(title, text_field(TITLE, title))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Thành phố Ví Dụ, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    b.line(AGENCY_BASIS)
    _agency_parties(b, rng)
    add_article(b, 1, "Chỉ định đại lý")
    b.line(
        "Bên giao đại lý chỉ định bên đại lý bán sản phẩm theo danh mục trong phụ lục, trên địa "
        "bàn đã thỏa thuận bằng văn bản."
    )
    add_article(b, 2, "Giá trị hợp đồng")
    _agency_value(b, rng)
    add_article(b, 3, "Hoa hồng, phạt vi phạm và thanh toán")
    b.line(
        "Hoa hồng đại lý là 6% doanh số thực thu, chưa bao gồm thuế giá trị gia tăng. Bên đại lý "
        "vi phạm nghĩa vụ thì chịu phạt 5% giá trị đơn hàng bị vi phạm."
    )
    b.line(f"Thanh toán hoa hồng: {AGENCY_PAYMENT}", text_field(PAYMENT_TERMS, AGENCY_PAYMENT))
    add_article(b, 4, "Thời hạn đại lý")
    _agency_term(b, signed)
    add_article(b, 5, "Điều khoản chung")
    for clause in pick_topics(rng, GENERAL_TOPICS, 8):
        b.line(clause)
    b.line(GATE_CLOSING_VI)
    signature_block(b, AGENCY_SIGN_ROLES, VI_SIGN_NOTE)
    return b.build()


def _agency_parties(b: DraftBuilder, rng: random.Random) -> None:
    principal = corpus.company_name(rng)
    agent = corpus.company_name(rng)
    while agent == principal:
        agent = corpus.company_name(rng)
    party_block(
        b,
        "BÊN GIAO ĐẠI LÝ (BÊN A)",
        principal,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=0,
        truth_role="BÊN GIAO ĐẠI LÝ",
        representative=corpus.person_name(rng),
    )
    party_block(
        b,
        "BÊN ĐẠI LÝ (BÊN B)",
        agent,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=1,
        truth_role="BÊN ĐẠI LÝ",
        representative=corpus.person_name(rng),
    )


def _agency_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 900_000_000, 2_400_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}), là doanh số dự kiến "
        "trong thời hạn đại lý.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


def _agency_term(b: DraftBuilder, signed: date) -> None:
    start = signed + timedelta(days=21)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Thời hạn đại lý: từ ngày {start_text.text} đến ngày {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )


def distribution(rng: random.Random) -> Draft:
    """Distribution agreement in English between two Vietnamese companies; numbered articles."""
    b = DraftBuilder("gt_distribution", Split.GATE, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    number = f"DA-{signed.year}/{rng.randint(100, 999)}"
    title = "DISTRIBUTION AGREEMENT"
    b.line(
        f"{title}          Ref. No. {number}",
        text_field(TITLE, title),
        text_field(CONTRACT_NUMBER, number),
    )
    place = english_date(signed)
    b.line(f"Vi Du City, {place}.", value_field(SIGNING_DATE, signed, place))
    b.line("This Agreement is made between the two companies named below.")
    _english_parties(b, rng)
    _english_articles(b, rng)
    b.line(GATE_CLOSING_EN)
    signature_block(b, ("FOR THE SUPPLIER", "FOR THE DISTRIBUTOR"), EN_SIGN_NOTE)
    return b.build()


def _english_parties(b: DraftBuilder, rng: random.Random) -> None:
    supplier = corpus.company_name(rng)
    distributor = corpus.company_name(rng)
    while distributor == supplier:
        distributor = corpus.company_name(rng)
    b.line("Supplier:", text_field(PARTY_ROLE, "Supplier", 0))
    b.line(supplier, text_field(PARTY_NAME, supplier, 0))
    b.line(f"Registered address: {corpus.address(rng)}")
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line(f"Tax identification number: {tax}", text_field(PARTY_TAX_CODE, tax, 0))
    b.line(f"Represented by {corpus.person_name(rng)}, Director.")
    b.line("Distributor:", text_field(PARTY_ROLE, "Distributor", 1))
    b.line(distributor, text_field(PARTY_NAME, distributor, 1))
    b.line(f"Registered address: {corpus.address(rng)}")
    dist_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line(f"Tax identification number: {dist_tax}", text_field(PARTY_TAX_CODE, dist_tax, 1))
    b.line(f"Represented by {corpus.person_name(rng)}, Director.")


def _english_articles(b: DraftBuilder, rng: random.Random) -> None:
    _english_article(b, 1, "Appointment")
    b.line(
        "The Supplier appoints the Distributor as a non-exclusive distributor of the Products in "
        "the Territory, on the terms of this Agreement."
    )
    _english_article(b, 2, "Price and value")
    _english_value(b, rng)
    b.line(
        "Pricing: the price list in force on the date of each order applies, and the Supplier "
        "may revise it on thirty days' written notice."
    )
    _english_article(b, 3, "Term")
    term = "twenty-four (24) months from the Effective Date"
    b.line(f"Term: {term}, unless ended earlier under Article 9.", text_field(DURATION, term))
    _english_article(b, 4, "Payment")
    b.line(
        f"Payment: {DISTRIBUTION_PAYMENT}",
        text_field(PAYMENT_TERMS, DISTRIBUTION_PAYMENT),
    )
    _english_article(b, 5, "Territory and minimum purchase")
    b.line(
        "Territory: the provinces and cities listed in Schedule 1, excluding the export zones. "
        "Minimum purchase: the quantities stated in Schedule 2, ordered in each quarter."
    )
    _english_article(b, 6, "Warranty")
    b.line(
        "Warranty: the Supplier warrants that the Products conform to the specifications for "
        "twelve months from delivery."
    )
    _english_article(b, 7, "Confidentiality")
    b.line(pick_en_topic(rng, "confidential"))
    _english_article(b, 8, "Notices and disputes")
    b.line(pick_en_topic(rng, "dispute"))
    b.line(pick_en_topic(rng, "notice"))
    _english_article(b, 9, "Termination")
    b.line(
        "Either party may end this Agreement by written notice if the other party commits a "
        "material breach and does not remedy it within thirty days."
    )
    _english_article(b, 10, "General")
    b.line(pick_en_topic(rng, "force"))
    b.line(pick_en_topic(rng, "amend"))


def _english_article(b: DraftBuilder, number: int, title: str) -> None:
    b.line(f"Article {number}. {title}")


def _english_value(b: DraftBuilder, rng: random.Random) -> None:
    value, words = rng.choice(USD_TERMS)
    usd = usd_text(value)
    b.line(
        f"Contract value: {usd} (Say: {words} US dollars only).",
        value_field(CONTRACT_VALUE, value, usd),
        value_field(CURRENCY, "USD", "USD"),
    )
