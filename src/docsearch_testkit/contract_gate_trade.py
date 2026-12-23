"""Trade families of the gate set (M15-T21): agency, distribution and subcontract.

Agency: number above a two-line bilingual title, a legal basis, a penalty and a value with
words. Distribution: English only, number beside the title, the term written as a duration.
Subcontract: letterhead, number below a three-line title, Roman headings, a deposit and an
advance beside the total. The subcontract has a start date and no end date.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_gate_text import (
    GATE_CLOSING_EN,
    GATE_CLOSING_VI,
    english_date,
    pick_en_clauses,
    pick_vi_clauses,
)
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    contract_number,
    date_field,
    random_date,
    random_vnd,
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

AGENCY_PAYMENT: Final = (
    "Bên giao trả hoa hồng hằng tháng, trong vòng mười ngày kể từ ngày nhận bảng kê doanh số đã "
    "được hai bên ký xác nhận."
)
DISTRIBUTION_PAYMENT: Final = (
    "The Distributor shall pay each invoice within thirty (30) days after receipt of a valid VAT "
    "invoice."
)
SUBCONTRACT_PAYMENT: Final = (
    "Bên A tạm ứng 30% giá trị đơn hàng trong vòng bảy ngày kể từ ngày nhận báo giá; phần còn lại "
    "được thanh toán trong mười ngày sau khi nhận đủ sản phẩm và biên bản giao nhận."
)
USD_TERMS: Final[tuple[tuple[Decimal, str], ...]] = (
    (Decimal("85000.00"), "Eighty-five thousand"),
    (Decimal("62500.00"), "Sixty-two thousand five hundred"),
    (Decimal("120000.00"), "One hundred twenty thousand"),
)


def agency(rng: random.Random) -> Draft:
    """Agency agreement: number above a bilingual title, a penalty, a dated term."""
    b = DraftBuilder("gt_agency", Split.GATE, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐĐL")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    title = "HỢP ĐỒNG ĐẠI LÝ\nAGENCY AGREEMENT"
    b.line(title, text_field(TITLE, title))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Thành phố Ví Dụ, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    b.line(
        "Căn cứ Luật Thương mại số 17/2005/QH99 ngày 14 tháng 6 năm 2005 và Nghị định số "
        "61/2031/NĐ-CP hướng dẫn luật này, hai bên thỏa thuận như sau."
    )
    _principal_block(b, rng)
    _agent_block(b, rng)
    _agency_value(b, rng)
    b.line(
        "Hoa hồng đại lý là 6% doanh số thực thu, chưa bao gồm thuế giá trị gia tăng. Bên đại lý "
        "vi phạm nghĩa vụ thì chịu phạt 5% giá trị đơn hàng bị vi phạm."
    )
    b.line(f"Thanh toán hoa hồng: {AGENCY_PAYMENT}", text_field(PAYMENT_TERMS, AGENCY_PAYMENT))
    _agency_term(b, signed)
    for clause in pick_vi_clauses(rng, 11):
        b.line(clause)
    b.line(GATE_CLOSING_VI)
    return b.build()


def _principal_block(b: DraftBuilder, rng: random.Random) -> None:
    name = corpus.company_name(rng)
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("BÊN GIAO ĐẠI LÝ (Principal):", text_field(PARTY_ROLE, "BÊN GIAO ĐẠI LÝ", 0))
    b.line(name, text_field(PARTY_NAME, name, 0))
    b.line(f"Trụ sở: {corpus.address(rng)}")
    b.line(f"Mã số thuế: {tax}", text_field(PARTY_TAX_CODE, tax, 0))
    b.line(f"Đại diện: {corpus.person_name(rng)}. Chức vụ: Tổng giám đốc.")


def _agent_block(b: DraftBuilder, rng: random.Random) -> None:
    name = corpus.company_name(rng)
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("BÊN ĐẠI LÝ (Agent):", text_field(PARTY_ROLE, "BÊN ĐẠI LÝ", 1))
    b.line(name, text_field(PARTY_NAME, name, 1))
    b.line("Số tài khoản: 000-111-222-333 tại ngân hàng đã thông báo bằng văn bản.")
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    b.line(f"Mã số thuế: {tax}", text_field(PARTY_TAX_CODE, tax, 1))


def _agency_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 900_000_000, 2_400_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}).",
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
    """Distribution agreement in English only: number beside the title, a term as a duration."""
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
    _english_parties(b, rng)
    _english_value(b, rng)
    term = "twenty-four (24) months from the Effective Date"
    b.line(f"Term: {term}, unless ended earlier under Clause 9.", text_field(DURATION, term))
    b.line(
        f"Payment: {DISTRIBUTION_PAYMENT}",
        text_field(PAYMENT_TERMS, DISTRIBUTION_PAYMENT),
    )
    b.line(
        "Territory: the provinces and cities listed in Schedule 1, excluding the export zones. "
        "Minimum purchase: the quantities stated in Schedule 2, ordered in each quarter."
    )
    b.line(
        "Pricing: the price list in force on the date of each order applies, and the Supplier "
        "may revise it on thirty days' written notice."
    )
    b.line(
        "Warranty: the Supplier warrants that the Products conform to the specifications for "
        "twelve months from delivery."
    )
    for clause in pick_en_clauses(rng, 10):
        b.line(clause)
    b.line(GATE_CLOSING_EN)
    return b.build()


def _english_parties(b: DraftBuilder, rng: random.Random) -> None:
    supplier = rng.choice(corpus.EN_COMPANIES)
    distributor = rng.choice([n for n in corpus.EN_COMPANIES if n != supplier])
    tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("Supplier:", text_field(PARTY_ROLE, "Supplier", 0))
    b.line(supplier, text_field(PARTY_NAME, supplier, 0))
    b.line(f"Registered address: {corpus.address(rng)}")
    b.line(f"Tax identification number: {tax}", text_field(PARTY_TAX_CODE, tax, 0))
    dist_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("Distributor:", text_field(PARTY_ROLE, "Distributor", 1))
    b.line(distributor, text_field(PARTY_NAME, distributor, 1))
    b.line(f"Represented by {corpus.person_name(rng)}, Director. Bank account: 555-666-777-888.")
    b.line(
        f"Tax identification number: {dist_tax}",
        text_field(PARTY_TAX_CODE, dist_tax, 1),
    )


def _english_value(b: DraftBuilder, rng: random.Random) -> None:
    value, words = rng.choice(USD_TERMS)
    usd = usd_text(value)
    b.line(
        f"Contract value: {usd} (Say: {words} US dollars only).",
        value_field(CONTRACT_VALUE, value, usd),
        value_field(CURRENCY, "USD", "USD"),
    )


def subcontract(rng: random.Random) -> Draft:
    """Processing contract: letterhead, number below a three-line title, Roman headings."""
    b = DraftBuilder("gt_subcontract", Split.GATE, CONTRACT)
    host = corpus.company_name(rng)
    b.line(f"{host.upper()}\n{corpus.address(rng)}")
    title = "HỢP ĐỒNG GIA CÔNG\nLINH KIỆN CƠ KHÍ\nTHEO ĐƠN ĐẶT HÀNG"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐGC-LK")
    b.line(f"(Số: {number})", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Hôm nay, {signed_text.text}, tại Thành phố Ví Dụ, các bên cùng thống nhất như sau.",
        date_field(SIGNING_DATE, signed_text),
    )
    _subcontract_parties(b, rng, host)
    _subcontract_prices(b, rng)
    _subcontract_term(b, signed)
    _subcontract_duties(b, rng)
    return b.build()


def _subcontract_parties(b: DraftBuilder, rng: random.Random, host: str) -> None:
    b.line("I. QUY ĐỊNH CHUNG")
    tax_a = corpus.spaced_mst(corpus.fake_mst(rng))
    role_a = "Bên đặt gia công (Bên A)"
    b.line(
        f"{role_a} là {host}, mã số thuế {tax_a}, địa chỉ {corpus.address(rng)}.",
        text_field(PARTY_ROLE, role_a, 0),
        text_field(PARTY_NAME, host, 0),
        text_field(PARTY_TAX_CODE, tax_a, 0),
    )
    contractor = corpus.company_name(rng)
    while contractor == host:
        contractor = corpus.company_name(rng)
    tax_b = corpus.spaced_mst(corpus.fake_mst(rng))
    role_b = "Bên nhận gia công (Bên B)"
    b.line(
        f"{role_b} là {contractor}, địa chỉ {corpus.address(rng)}, mã số thuế {tax_b}.",
        text_field(PARTY_ROLE, role_b, 1),
        text_field(PARTY_NAME, contractor, 1),
        text_field(PARTY_TAX_CODE, tax_b, 1),
    )
    b.line("Thuế giá trị gia tăng theo quy định được tính riêng, không nằm trong đơn giá dưới đây.")


def _subcontract_prices(b: DraftBuilder, rng: random.Random) -> None:
    b.line("II. ĐƠN GIÁ VÀ THANH TOÁN")
    unit = rng.randrange(8_000, 60_000, 500)
    b.line(f"Đơn giá gia công là {vnd_text(unit, 'đồng')} cho mỗi sản phẩm đạt chất lượng.")
    deposit = random_vnd(rng, 300_000_000, 600_000_000)
    b.line(
        f"Bên A đặt cọc {vnd_text(deposit, 'đồng')} trong vòng bảy ngày kể từ ngày ký để bảo đảm "
        "đơn hàng đầu tiên."
    )
    b.line("III. GIÁ TRỊ HỢP ĐỒNG")
    total = random_vnd(rng, 2_000_000_000, 4_000_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị hợp đồng là {amount}.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(f"Thanh toán: {SUBCONTRACT_PAYMENT}", text_field(PAYMENT_TERMS, SUBCONTRACT_PAYMENT))


def _subcontract_term(b: DraftBuilder, signed: date) -> None:
    b.line("IV. HIỆU LỰC")
    start_text = written_date(signed + timedelta(days=16), long_form=False)
    b.line(
        f"Hợp đồng có hiệu lực từ ngày {start_text.text} và được thực hiện đến khi hai bên hoàn "
        "tất nghĩa vụ đã cam kết.",
        date_field(START_DATE, start_text),
    )


def _subcontract_duties(b: DraftBuilder, rng: random.Random) -> None:
    b.line("V. TRÁCH NHIỆM CÁC BÊN")
    b.line(
        "Giao hàng chậm, bên B chịu phạt 0,1% giá trị phần hàng chậm giao cho mỗi ngày chậm trễ."
    )
    for clause in pick_vi_clauses(rng, 8):
        b.line(clause)
    b.line(GATE_CLOSING_VI)
