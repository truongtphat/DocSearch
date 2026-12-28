"""Processing family of the gate set (M15-T21, rewritten in M15-T43).

Names and tax codes come from ``corpus``; every sentence is written for this project.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_gate_clauses import GENERAL_TOPICS, pick_topics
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
    words_vnd,
    written_date,
    year_end,
)
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    END_DATE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
    Split,
)

SUBCONTRACT_BASIS: Final = (
    "Căn cứ Bộ luật Dân sự, Luật Thương mại số 36/2005/QH11 và nhu cầu gia công của bên A; bên B "
    "có đủ năng lực sản xuất các linh kiện theo yêu cầu."
)
SUBCONTRACT_PAYMENT: Final = (
    "Bên A tạm ứng 30% giá trị đơn hàng trong vòng bảy ngày kể từ ngày nhận báo giá; phần còn lại "
    "được thanh toán trong mười ngày sau khi nhận đủ sản phẩm và biên bản giao nhận."
)
SUBCONTRACT_SIGN_ROLES: Final = ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B")
SIGN_NOTE: Final = "(Ký và ghi rõ họ tên)"


def subcontract(rng: random.Random) -> Draft:
    """Processing contract for metal parts: header, title, numbered articles, value and term."""
    b = DraftBuilder("gt_subcontract", Split.GATE, CONTRACT)
    add_national_header(b)
    title = "HỢP ĐỒNG GIA CÔNG\nLINH KIỆN CƠ KHÍ\nTHEO ĐƠN ĐẶT HÀNG"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐGC-LK")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(
        f"Hôm nay, {signed_text.text}, tại Thành phố Ví Dụ, hai bên cùng ký hợp đồng này.",
        date_field(SIGNING_DATE, signed_text),
    )
    b.line(SUBCONTRACT_BASIS)
    _subcontract_parties(b, rng)
    add_article(b, 1, "Đối tượng gia công")
    b.line(
        "Bên B nhận gia công các linh kiện cơ khí theo đơn đặt hàng từng đợt do bên A gửi, đúng "
        "bản vẽ và tiêu chuẩn kỹ thuật đã thống nhất."
    )
    add_article(b, 2, "Đơn giá và tiền đặt cọc")
    _subcontract_prices(b, rng)
    add_article(b, 3, "Giá trị hợp đồng và thanh toán")
    _subcontract_value(b, rng)
    add_article(b, 4, "Thời hạn gia công")
    _subcontract_term(b, signed)
    obligations = pick_topics(rng, ("safety", "insurance", "subcontract", "records"), 5)
    general = pick_topics(rng, GENERAL_TOPICS, 3)
    add_article(b, 5, "Trách nhiệm các bên")
    b.line(
        "Giao hàng chậm, bên B chịu phạt 0,1% giá trị phần hàng chậm giao cho mỗi ngày chậm trễ."
    )
    for clause in obligations:
        b.line(clause)
    add_article(b, 6, "Điều khoản chung")
    for clause in general:
        b.line(clause)
    b.line(GATE_CLOSING_VI)
    signature_block(b, SUBCONTRACT_SIGN_ROLES, SIGN_NOTE)
    return b.build()


def _subcontract_parties(b: DraftBuilder, rng: random.Random) -> None:
    host = corpus.company_name(rng)
    contractor = corpus.company_name(rng)
    while contractor == host:
        contractor = corpus.company_name(rng)
    party_block(
        b,
        "BÊN ĐẶT GIA CÔNG (BÊN A)",
        host,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=0,
        truth_role="BÊN ĐẶT GIA CÔNG",
        representative=corpus.person_name(rng),
    )
    party_block(
        b,
        "BÊN NHẬN GIA CÔNG (BÊN B)",
        contractor,
        corpus.spaced_mst(corpus.fake_mst(rng)),
        corpus.address(rng),
        index=1,
        truth_role="BÊN NHẬN GIA CÔNG",
        representative=corpus.person_name(rng),
    )


def _subcontract_prices(b: DraftBuilder, rng: random.Random) -> None:
    unit = rng.randrange(8_000, 60_000, 500)
    b.line(f"Đơn giá gia công là {vnd_text(unit, 'đồng')} cho mỗi sản phẩm đạt chất lượng.")
    deposit = random_vnd(rng, 300_000_000, 600_000_000)
    b.line(
        f"Bên A đặt cọc {vnd_text(deposit, 'đồng')} trong vòng bảy ngày kể từ ngày ký để bảo đảm "
        "đơn hàng đầu tiên."
    )
    b.line("Thuế giá trị gia tăng được tính riêng, không nằm trong đơn giá gia công.")


def _subcontract_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 2_000_000_000, 4_000_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}).",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(f"Thanh toán: {SUBCONTRACT_PAYMENT}", text_field(PAYMENT_TERMS, SUBCONTRACT_PAYMENT))


def _subcontract_term(b: DraftBuilder, signed: date) -> None:
    start = signed + timedelta(days=16)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Thời hạn gia công: từ ngày {start_text.text} đến ngày {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
