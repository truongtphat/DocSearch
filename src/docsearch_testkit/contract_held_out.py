"""Held-out contracts of the synthetic set (M15-T43): used only to measure, never to tune.

Rules and tests of product code must not name these modules or families (guard test
``tests/unit/testkit/test_held_out_guard.py``). The families of this module and of
``contract_held_out_more`` and ``contract_held_out_last`` are written from general knowledge of
Vietnamese contracts; their shared text is in ``contract_held_out_text``.
"""

from __future__ import annotations

import random
from datetime import timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_held_out_last import LAST_CONTRACTS
from docsearch_testkit.contract_held_out_more import MORE_CONTRACTS
from docsearch_testkit.contract_held_out_text import (
    GENERAL_TOPICS,
    VI_CLOSING,
    VI_NOTE,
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
    year_end,
)
from docsearch_testkit.field_truth import (
    APPENDIX_OF,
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
FRAMEWORK_BASIS: Final = (
    "Căn cứ Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015, Luật Thương mại số "
    "36/2005/QH11 ngày 14 tháng 6 năm 2005 và nhu cầu mua vật tư thường xuyên của bên A, hai bên "
    "thỏa thuận ký hợp đồng khung với các nội dung sau đây."
)
FRAMEWORK_PAYMENT: Final = (
    "Bên B thanh toán cho từng đơn hàng trong vòng 30 ngày kể từ ngày nhận đủ hàng và hóa đơn giá "
    "trị gia tăng hợp lệ."
)
APPENDIX_PAYMENT: Final = (
    "Bên B thanh toán hằng quý, trong vòng mười lăm ngày kể từ ngày nhận biên bản xác nhận khối "
    "lượng bảo trì có chữ ký của hai bên."
)
APPENDIX_ITEMS: Final[tuple[str, ...]] = (
    "Bảo trì định kỳ hệ thống điện",
    "Kiểm tra và hiệu chỉnh thiết bị đo",
    "Vệ sinh và bôi trơn dây chuyền",
    "Thay thế vật tư hao mòn theo định mức",
)
PROVIDER_ROLE: Final = "BÊN A (BÊN CUNG CẤP DỊCH VỤ)"
CLIENT_ROLE: Final = "BÊN B (KHÁCH HÀNG)"


def framework_supply(rng: random.Random) -> Draft:
    """Framework contract for supplies: a national header, a long legal basis, a value estimate."""
    b = DraftBuilder("framework_supply", HELD_OUT, CONTRACT)
    add_national_header(b)
    title = "HỢP ĐỒNG KHUNG MUA BÁN VẬT TƯ"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐK-VT")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    place = written_date(signed, long_form=False)
    b.line(f"Lập tại Thành phố Ví Dụ, ngày {place.text}.", date_field(SIGNING_DATE, place))
    b.line(FRAMEWORK_BASIS)
    _framework_parties(b, rng)
    add_article(b, 1, "Đối tượng và cách đặt hàng")
    b.line(
        "Bên A bán và bên B mua các loại vật tư theo danh mục và đơn giá ghi trong từng đơn đặt "
        "hàng; mỗi đơn có số thứ tự riêng và là một phần không tách rời của hợp đồng này."
    )
    add_article(b, 2, "Giá trị ước tính và thời hạn")
    _framework_value(b, rng)
    start = written_date(signed + timedelta(days=30), long_form=False)
    b.line(
        f"Hợp đồng có hiệu lực từ ngày {start.text} và có thời hạn hai mươi bốn (24) tháng kể từ "
        "ngày đó.",
        date_field(START_DATE, start),
        text_field(DURATION, "hai mươi bốn (24) tháng"),
    )
    acceptance = pick_topics(rng, ("acceptance",), 1)
    records = pick_topics(rng, ("records",), 1)
    clauses = pick_topics(rng, GENERAL_TOPICS, 8)
    add_article(b, 3, "Giao hàng và nghiệm thu")
    b.line(acceptance[0])
    b.line(records[0])
    add_article(b, 4, "Thanh toán")
    b.line(f"Thanh toán: {FRAMEWORK_PAYMENT}", text_field(PAYMENT_TERMS, FRAMEWORK_PAYMENT))
    add_article(b, 5, "Điều khoản chung")
    for clause in clauses:
        b.line(clause)
    b.line(VI_CLOSING)
    signature_block(b, ("ĐẠI DIỆN BÊN BÁN", "ĐẠI DIỆN BÊN MUA"), VI_NOTE)
    return b.build()


def _framework_parties(b: DraftBuilder, rng: random.Random) -> None:
    seller = corpus.company_name(rng)
    seller_tax = corpus.fake_mst(rng)
    b.line(
        f"BÊN BÁN (Bên A): {seller}.",
        text_field(PARTY_ROLE, "BÊN BÁN", 0),
        text_field(PARTY_NAME, seller, 0),
    )
    b.line(
        f"Mã số thuế: {seller_tax}; địa chỉ trụ sở: {corpus.address(rng)}.",
        text_field(PARTY_TAX_CODE, seller_tax, 0),
    )
    b.line(f"Đại diện: {corpus.person_name(rng)}, Tổng giám đốc.")
    buyer = corpus.company_name(rng)
    buyer_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    b.line("BÊN MUA (Bên B):", text_field(PARTY_ROLE, "BÊN MUA", 1))
    b.line(buyer, text_field(PARTY_NAME, buyer, 1))
    b.line(
        f"Địa chỉ: {corpus.address(rng)}. Mã số thuế: {buyer_tax}.",
        text_field(PARTY_TAX_CODE, buyer_tax, 1),
    )
    b.line(f"Đại diện: {corpus.person_name(rng)}, Giám đốc.")


def _framework_value(b: DraftBuilder, rng: random.Random) -> None:
    total = random_vnd(rng, 1_200_000_000, 2_600_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Giá trị ước tính của hợp đồng khung là {amount} (Bằng chữ: {words_vnd(total)}), chưa "
        "bao gồm thuế giá trị gia tăng.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


APPENDIX_MONTHS: Final = 12  # the price list runs from the start date to the end date


def price_appendix(rng: random.Random) -> Draft:
    """Price appendix to a maintenance contract: the main number, two parties, a price list."""
    b = DraftBuilder("price_appendix", HELD_OUT, CONTRACT)
    title = "PHỤ LỤC SỐ 03 - BẢNG GIÁ DỊCH VỤ BẢO TRÌ"
    b.line(title, text_field(TITLE, title))
    main = contract_number(rng, 2025, "HĐBT-TV")
    b.line(
        f"Phụ lục này bổ sung bảng giá cho hợp đồng số {main} đã ký giữa các bên.",
        text_field(APPENDIX_OF, main),
    )
    signed = random_date(rng, CONTRACT_YEARS)
    signed_text = written_date(signed, long_form=True)
    b.line(f"Thành phố Ví Dụ, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    _appendix_parties(b, rng)
    add_article(b, 1, "Bảng giá")
    monthly = 0
    for position, item in enumerate(rng.sample(APPENDIX_ITEMS, 3), start=1):
        visits = rng.randint(1, 4)
        price = random_vnd(rng, 400_000, 2_500_000)
        monthly += visits * price
        b.line(
            f"{position}. {item}: {visits} lần mỗi tháng, đơn giá {vnd_text(price, 'đồng')} "
            "cho mỗi lần."
        )
    _appendix_value(b, monthly * APPENDIX_MONTHS)
    add_article(b, 2, "Hiệu lực")
    start = written_date(signed.replace(year=signed.year + 1, month=3, day=1), long_form=False)
    end = written_date(year_end(start.value), long_form=False)
    b.line(
        f"Bảng giá có hiệu lực từ ngày {start.text} đến ngày {end.text}.",
        date_field(START_DATE, start),
        date_field(END_DATE, end),
    )
    add_article(b, 3, "Thanh toán")
    b.line(f"Thanh toán: {APPENDIX_PAYMENT}", text_field(PAYMENT_TERMS, APPENDIX_PAYMENT))
    add_article(b, 4, "Điều khoản thi hành")
    for clause in pick_topics(rng, GENERAL_TOPICS, 9):
        b.line(clause)
    b.line("Phụ lục này có hiệu lực như hợp đồng chính và được lập thành hai bản.")
    signature_block(b, ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B"), VI_NOTE)
    return b.build()


def _appendix_parties(b: DraftBuilder, rng: random.Random) -> None:
    provider = corpus.company_name(rng)
    client = corpus.company_name(rng)
    while client == provider:
        client = corpus.company_name(rng)
    party_block(
        b,
        PROVIDER_ROLE,
        provider,
        corpus.fake_mst(rng),
        corpus.address(rng),
        index=0,
        tax_first=True,
        representative=corpus.person_name(rng),
        truth_role="BÊN CUNG CẤP DỊCH VỤ",
    )
    party_block(
        b,
        CLIENT_ROLE,
        client,
        corpus.fake_mst(rng),
        corpus.address(rng),
        index=1,
        representative=corpus.person_name(rng),
        truth_role="KHÁCH HÀNG",
    )


def _appendix_value(b: DraftBuilder, total: int) -> None:
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị phụ lục trong mười hai tháng là {amount} (Bằng chữ: {words_vnd(total)}), "
        "chưa gồm thuế giá trị gia tăng.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )


HELD_OUT_CONTRACTS: Final[tuple[Family, ...]] = (
    Family("framework_supply", HELD_OUT, framework_supply),
    Family("price_appendix", HELD_OUT, price_appendix),
    *MORE_CONTRACTS,
    *LAST_CONTRACTS,
)
