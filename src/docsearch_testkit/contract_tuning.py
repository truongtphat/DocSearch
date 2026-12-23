"""Tuning families of the synthetic contracts (M15-T02): rules may be written against these.

Sale, service and lease are here; labour and appendix are in ``contract_tuning_staff`` (split
for size). Each family has its own labels, order and wording. Traps (see the notes of each
family): a deposit and other amounts, a party with no tax code, a missing contract value, a branch
tax code, a name in capitals over two lines, a payment passage on page 2. Every name, address and
tax code is fictional.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CLOSING,
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
    add_article,
    add_clauses,
    add_national_header,
    contract_number,
    date_field,
    party_block,
    pick_clauses,
    random_date,
    random_vnd,
    split_in_two,
    text_field,
    usd_text,
    value_field,
    vnd_text,
    words_usd,
    words_vnd,
    written_date,
    year_end,
)
from docsearch_testkit.contract_tuning_staff import appendix, labour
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

SALE_PAYMENT: Final = (
    "Bên mua thanh toán một lần 100% giá trị hợp đồng trong vòng 30 ngày kể từ ngày nhận đủ "
    "hàng hóa và hóa đơn giá trị gia tăng hợp lệ."
)
SERVICE_PAYMENT: Final = (
    "Bên B thanh toán theo từng quý, mỗi kỳ trong vòng 15 ngày kể từ ngày nhận biên bản nghiệm "
    "thu có xác nhận của hai bên."
)
LEASE_PAYMENT: Final = (
    "Tiền thuê được thanh toán vào đầu mỗi tháng, bằng chuyển khoản vào tài khoản của bên cho "
    "thuê đã thông báo bằng văn bản."
)


def sale(rng: random.Random) -> Draft:
    """Sale of goods. Trap: the buyer's name in capitals over two lines."""
    b = DraftBuilder("sale", Split.TUNING, CONTRACT)
    title = "HỢP ĐỒNG MUA BÁN HÀNG HÓA"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐMB-SM")
    b.line(f"Số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Thành phố Ví Dụ, {signed_text.text}.", date_field(SIGNING_DATE, signed_text))
    b.line(
        "Căn cứ Bộ luật Dân sự và nhu cầu thực tế của hai bên, các bên thống nhất ký hợp đồng "
        "với các nội dung sau đây."
    )
    seller = corpus.company_name(rng)
    seller_tax = corpus.spaced_mst(corpus.fake_mst(rng))
    party_block(
        b,
        "BÊN BÁN",
        seller,
        seller_tax,
        corpus.address(rng),
        index=0,
        representative=corpus.person_name(rng),
    )
    buyer_passage = split_in_two(corpus.company_name(rng))
    party_block(b, "BÊN MUA", buyer_passage, corpus.fake_mst(rng), corpus.address(rng), index=1)
    b.line("Đối tượng hợp đồng là hàng hóa theo danh mục, số lượng và quy cách ghi trong phụ lục.")
    total = random_vnd(rng, 200_000_000, 2_000_000_000)
    amount = vnd_text(total, "đồng")
    b.line(
        f"Tổng giá trị hợp đồng là {amount} (Bằng chữ: {words_vnd(total)}).",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "đồng"),
    )
    b.line(f"Thanh toán: {SALE_PAYMENT}", text_field(PAYMENT_TERMS, SALE_PAYMENT))
    start = signed + timedelta(days=1)
    start_text = written_date(start, long_form=False)
    end_text = written_date(year_end(start), long_form=False)
    b.line(
        f"Thời hạn hiệu lực: từ ngày {start_text.text} đến ngày {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


def service(rng: random.Random) -> Draft:
    """Service contract. Traps: a branch tax code; a duration written instead of an end date."""
    b = DraftBuilder("service", Split.TUNING, CONTRACT)
    b.line("CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM")
    b.line("Độc lập - Tự do - Hạnh phúc")
    title = "HỢP ĐỒNG CUNG CẤP DỊCH VỤ"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐDV")
    b.line(f"Số hợp đồng: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=True)
    b.line(f"Hôm nay, {signed_text.text}, hai bên gồm:", date_field(SIGNING_DATE, signed_text))
    provider = corpus.company_name(rng)
    branch_tax = f"{corpus.fake_mst(rng)}-001"
    b.line(
        f"Bên cung cấp dịch vụ (Bên A): {provider}, mã số thuế {branch_tax}, "
        f"địa chỉ {corpus.address(rng)}.",
        text_field(PARTY_ROLE, "Bên cung cấp dịch vụ", 0),
        text_field(PARTY_NAME, provider, 0),
        text_field(PARTY_TAX_CODE, branch_tax, 0),
    )
    customer = corpus.company_name(rng)
    b.line(
        f"Bên sử dụng dịch vụ (Bên B): {customer}, địa chỉ {corpus.address(rng)}.",
        text_field(PARTY_ROLE, "Bên sử dụng dịch vụ", 1),
        text_field(PARTY_NAME, customer, 1),
    )
    value = Decimal(f"{rng.randint(5000, 30000)}.00")
    usd = usd_text(value)
    b.line(
        f"Giá trị hợp đồng: {usd} (Bằng chữ: {words_usd(int(value))}).",
        value_field(CONTRACT_VALUE, value, usd),
        value_field(CURRENCY, "USD", "USD"),
    )
    b.line(
        "Thời hạn thực hiện: 12 tháng kể từ ngày ký.",
        text_field(DURATION, "12 tháng kể từ ngày ký"),
    )
    clauses = pick_clauses(rng, 13)
    add_article(b, 2, "Trách nhiệm của các bên")
    for clause in clauses[:5]:
        b.line(clause)
    add_article(b, 3, "Phương thức thanh toán")
    b.line(SERVICE_PAYMENT, text_field(PAYMENT_TERMS, SERVICE_PAYMENT))
    add_article(b, 4, "Điều khoản chung")
    for clause in clauses[5:]:
        b.line(clause)
    b.line(CLOSING)
    return b.build()


def lease(rng: random.Random) -> Draft:
    """Lease of premises. Trap: a deposit written as an amount that is no field."""
    b = DraftBuilder("lease", Split.TUNING, CONTRACT)
    add_national_header(b)
    title = "HỢP ĐỒNG THUÊ NHÀ XƯỞNG"
    b.line(title, text_field(TITLE, title))
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐTNX")
    b.line(f"Hợp đồng số: {number}", text_field(CONTRACT_NUMBER, number))
    signed_text = written_date(signed, long_form=False)
    b.line(
        f"Lập tại Thành phố Ví Dụ, ngày {signed_text.text}.",
        date_field(SIGNING_DATE, signed_text),
    )
    lessor = corpus.company_name(rng)
    party_block(
        b,
        "BÊN CHO THUÊ",
        lessor,
        corpus.fake_mst(rng),
        corpus.address(rng),
        index=0,
        tax_first=True,
    )
    lessee = corpus.company_name(rng)
    while lessee == lessor:  # nobody leases from themselves
        lessee = corpus.company_name(rng)
    party_block(
        b,
        "BÊN THUÊ",
        lessee,
        corpus.fake_mst(rng),
        corpus.address(rng),
        index=1,
        representative=corpus.person_name(rng),
    )
    b.line(
        "Bên cho thuê đồng ý cho bên thuê sử dụng nhà xưởng theo diện tích ghi trong phụ lục "
        "đính kèm để sản xuất và kinh doanh."
    )
    total = random_vnd(rng, 300_000_000, 600_000_000)
    deposit = random_vnd(rng, 100_000_000, 200_000_000)
    amount = vnd_text(total, "VNĐ")
    b.line(
        f"Tổng tiền thuê trong thời hạn: {amount}.",
        value_field(CONTRACT_VALUE, Decimal(total), amount),
        value_field(CURRENCY, "VND", "VNĐ"),
    )
    b.line(f"Tiền đặt cọc: {vnd_text(deposit, 'VNĐ')}, bên thuê đã nộp trước khi ký hợp đồng.")
    start = date(signed.year + 1, 3, 1)
    start_text = written_date(start, long_form=False)
    end_text = written_date(date(start.year + 5, 2, 28), long_form=False)
    b.line(
        f"Thời hạn thuê: từ ngày {start_text.text} đến ngày {end_text.text}.",
        date_field(START_DATE, start_text),
        date_field(END_DATE, end_text),
    )
    b.line(f"Thanh toán tiền thuê: {LEASE_PAYMENT}", text_field(PAYMENT_TERMS, LEASE_PAYMENT))
    add_clauses(b, rng, rng.randint(12, 14))
    return b.build()


TUNING_CONTRACTS: Final[tuple[Family, ...]] = (
    Family("sale", Split.TUNING, sale),
    Family("service", Split.TUNING, service),
    Family("lease", Split.TUNING, lease),
    Family("labour", Split.TUNING, labour),
    Family("appendix", Split.TUNING, appendix),
)
