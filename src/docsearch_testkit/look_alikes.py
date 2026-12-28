"""Look-alikes (M15-T02): documents that mention a contract but are not contracts.

Each one names a contract number in its text, has a date and an amount, and is written at the
length of a real paper (15 to 40 lines). Each has ``doc_type`` None and no fields, so a rule that
fires on the words "hợp đồng" alone is measured as wrong. Some look like contracts: they have
parties in blocks, with fictional tax codes that fail the checksum, and numbered articles.
Tuning: acceptance minutes, quotation, payment request, letter, guarantee letter (M15-T40),
liquidation minutes and purchase order (moved from held out in M15-T43).
"""

from __future__ import annotations

import random
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
    add_article,
    add_national_header,
    contract_number,
    pick_clauses,
    random_date,
    random_vnd,
    vnd_text,
    words_vnd,
    written_date,
)
from docsearch_testkit.field_truth import Split

ITEMS: Final[tuple[str, ...]] = (
    "Bộ van điều khiển công nghiệp",
    "Máy bơm ly tâm loại nhỏ",
    "Tủ điện điều khiển tự động",
    "Ống thép đúc đường kính trung bình",
)


def _builder(family: str, split: Split) -> DraftBuilder:
    """A builder for a document that is not a contract: its doc_type is None."""
    return DraftBuilder(family, split, None)


def _party(builder: DraftBuilder, rng: random.Random, role: str) -> None:
    """A party in a block of plain lines: role, name, tax code (fails the checksum), address."""
    builder.line(f"{role}:")
    builder.line(corpus.company_name(rng))
    builder.line(f"Mã số thuế: {corpus.spaced_mst(corpus.fake_mst(rng))}")
    builder.line(f"Địa chỉ: {corpus.address(rng)}")


def _date_line(rng: random.Random) -> str:
    """A full date written in the long form, e.g. ``ngày 05 tháng 3 năm 2026``."""
    return written_date(random_date(rng, CONTRACT_YEARS), long_form=True).text


def _short_date(rng: random.Random) -> str:
    return written_date(random_date(rng, CONTRACT_YEARS), long_form=False).text


def acceptance_minutes(rng: random.Random) -> Draft:
    """Minutes of acceptance of one stage of work, with two parties and numbered articles."""
    b = _builder("acceptance_minutes", Split.TUNING)
    add_national_header(b)
    number = contract_number(rng, 2026, "HĐ-KT")
    b.line("BIÊN BẢN NGHIỆM THU KHỐI LƯỢNG")
    b.line(f"(Thực hiện theo HỢP ĐỒNG số {number})")
    b.line(
        f"Hôm nay, ngày {_short_date(rng)}, tại Thành phố Ví Dụ, các bên tiến hành nghiệm thu "
        f"khối lượng công việc đợt {rng.randint(1, 9)} theo hợp đồng đã ký."
    )
    _party(b, rng, "BÊN A (BÊN GIAO)")
    _party(b, rng, "BÊN B (BÊN NHẬN)")
    clauses = pick_clauses(rng, 6)
    add_article(b, 1, "Khối lượng nghiệm thu")
    b.line(clauses[0])
    b.line(clauses[1])
    add_article(b, 2, "Giá trị nghiệm thu")
    value = random_vnd(rng, 20_000_000, 90_000_000)
    b.line(
        f"Giá trị khối lượng được nghiệm thu là {vnd_text(value, 'đồng')}, chưa bao gồm thuế "
        "giá trị gia tăng."
    )
    add_article(b, 3, "Kết luận")
    b.line(clauses[2])
    b.line(clauses[3])
    add_article(b, 4, "Điều khoản thi hành")
    b.line(clauses[4])
    b.line(clauses[5])
    b.line("Biên bản được lập thành hai bản có giá trị như nhau.")
    return b.build()


def quotation(rng: random.Random) -> Draft:
    """A price quotation that proposes to sign a contract on a stated form. Sender, no parties."""
    b = _builder("quotation", Split.TUNING)
    add_national_header(b)
    number = contract_number(rng, 2026, "HĐ-MẪU")
    b.line("BÁO GIÁ")
    b.line(f"Đơn vị báo giá: {corpus.company_name(rng)}, địa chỉ {corpus.address(rng)}.")
    b.line(f"Thành phố Ví Dụ, {_date_line(rng)}.")
    b.line(f"Kính gửi: {corpus.company_name(rng)}.")
    b.line("Căn cứ nhu cầu của quý khách, chúng tôi báo giá các hạng mục sau, đơn vị tính đồng.")
    for position, item in enumerate(rng.sample(ITEMS, 3), start=1):
        price = random_vnd(rng, 500_000, 9_000_000)
        b.line(
            f"{position}. {item}: số lượng {rng.randint(5, 80)} chiếc, đơn giá "
            f"{vnd_text(price, 'đồng')}."
        )
    total = random_vnd(rng, 10_000_000, 90_000_000)
    b.line(f"Tổng chi phí báo giá: {vnd_text(total, 'đồng')}, chưa bao gồm thuế giá trị gia tăng.")
    b.line("Báo giá có hiệu lực trong vòng 30 ngày kể từ ngày phát hành.")
    b.line(f"Nếu đồng ý, hai bên sẽ lập hợp đồng theo mẫu số {number} để thực hiện.")
    for clause in pick_clauses(rng, 3):
        b.line(clause)
    b.line(f"Người báo giá: {corpus.person_name(rng)}.")
    return b.build()


def payment_request(rng: random.Random) -> Draft:
    """A request for payment of one instalment, with two parties and an amount."""
    b = _builder("payment_request", Split.TUNING)
    number = contract_number(rng, 2026, "HĐMB-SM")
    b.line("ĐỀ NGHỊ THANH TOÁN")
    b.line(f"Số: {rng.randint(10, 99)}/ĐNTT")
    b.line(f"Ngày lập: {_date_line(rng)}.")
    b.line(
        f"Căn cứ hợp đồng số {number} và biên bản nghiệm thu đợt {rng.randint(1, 6)} đã có chữ "
        "ký của hai bên, đề nghị thanh toán như sau."
    )
    _party(b, rng, "BÊN ĐỀ NGHỊ (BÊN BÁN)")
    _party(b, rng, "BÊN THANH TOÁN (BÊN MUA)")
    amount = random_vnd(rng, 20_000_000, 80_000_000)
    add_article(b, 1, "Số tiền đề nghị thanh toán")
    b.line(
        f"Số tiền đề nghị thanh toán là {vnd_text(amount, 'đồng')} (Bằng chữ: {words_vnd(amount)})."
    )
    add_article(b, 2, "Hình thức thanh toán")
    b.line("Đề nghị chuyển khoản vào tài khoản đã đăng ký với bên thanh toán trong vòng năm ngày.")
    add_article(b, 3, "Hồ sơ kèm theo")
    for clause in pick_clauses(rng, 3):
        b.line(clause)
    return b.build()


def letter(rng: random.Random) -> Draft:
    """An official letter asking for the progress of a contract. A sender, no parties."""
    b = _builder("letter", Split.TUNING)
    number = contract_number(rng, 2026, "HĐ-DV")
    b.line(corpus.company_name(rng).upper())
    b.line(f"Số: {rng.randint(10, 99)}/CV-KD")
    b.line(f"Thành phố Ví Dụ, {_date_line(rng)}.")
    b.line("CÔNG VĂN")
    b.line(f"Về việc: xác nhận tiến độ thực hiện hợp đồng số {number}.")
    b.line("Kính gửi: Ban quản lý dự án.")
    paid = random_vnd(rng, 50_000_000, 150_000_000)
    b.line(
        f"Căn cứ hợp đồng số {number}, công ty chúng tôi đã thực hiện giai đoạn một với giá trị "
        f"nghiệm thu {vnd_text(paid, 'đồng')}."
    )
    for clause in pick_clauses(rng, 5):
        b.line(clause)
    b.line("Đề nghị quý đơn vị cho biết tiến độ thực hiện và các vướng mắc còn tồn tại.")
    b.line("Trân trọng cảm ơn.")
    b.line(f"GIÁM ĐỐC {corpus.person_name(rng).upper()}")
    return b.build()


def liquidation_minutes(rng: random.Random) -> Draft:
    """Minutes that close a contract: titled with the word contract, two parties, articles."""
    b = _builder("liquidation_minutes", Split.TUNING)
    add_national_header(b)
    number = contract_number(rng, 2025, "HĐTL-TV")
    b.line("BIÊN BẢN THANH LÝ HỢP ĐỒNG")
    b.line(f"Thanh lý hợp đồng số {number}, ký ngày {_short_date(rng)}.")
    b.line("Hôm nay, các bên cùng kiểm tra và xác nhận việc thanh lý hợp đồng nêu trên.")
    _party(b, rng, "BÊN A")
    _party(b, rng, "BÊN B")
    clauses = pick_clauses(rng, 4)
    add_article(b, 1, "Thanh lý hợp đồng")
    b.line(f"Hai bên thống nhất thanh lý hợp đồng số {number} kể từ ngày ký biên bản này.")
    add_article(b, 2, "Công nợ và giá trị còn lại")
    remaining = random_vnd(rng, 1_000_000, 9_000_000)
    b.line(
        f"Số tiền còn lại phải thanh toán là {vnd_text(remaining, 'đồng')}, bên B đã xác nhận "
        "đã nhận đủ."
    )
    add_article(b, 3, "Cam kết của các bên")
    b.line(clauses[0])
    b.line(clauses[1])
    b.line(clauses[2])
    add_article(b, 4, "Hiệu lực")
    b.line(clauses[3])
    b.line("Biên bản được lập thành hai bản có giá trị như nhau và có chữ ký của hai bên.")
    return b.build()


def purchase_order(rng: random.Random) -> Draft:
    """A purchase order under a framework contract, with two parties and an amount."""
    b = _builder("purchase_order", Split.TUNING)
    number = contract_number(rng, 2026, "HĐKHUNG")
    b.line("ĐƠN ĐẶT HÀNG")
    b.line(f"Số: {rng.randint(10, 99)}/ĐĐH")
    b.line(f"Ngày đặt: {_short_date(rng)}.")
    b.line(f"Theo hợp đồng khung số {number}, bên mua đặt hàng các mặt hàng sau.")
    _party(b, rng, "BÊN MUA (BUYER)")
    _party(b, rng, "BÊN BÁN (SELLER)")
    add_article(b, 1, "Hàng hóa đặt mua")
    for position, item in enumerate(rng.sample(ITEMS, 3), start=1):
        b.line(f"{position}. {item}: số lượng {rng.randint(10, 300)} thùng.")
    add_article(b, 2, "Giao nhận và thanh toán")
    total = random_vnd(rng, 30_000_000, 120_000_000)
    b.line(f"Tổng giá trị đơn hàng là {vnd_text(total, 'đồng')}.")
    b.line(
        "Hàng hóa được giao trong vòng 14 ngày kể từ ngày đặt, đúng quy cách và nhãn đã thống nhất."
    )
    for clause in pick_clauses(rng, 2):
        b.line(clause)
    return b.build()


def guarantee_letter(rng: random.Random) -> Draft:
    """A bank guarantee letter for a contractor: letterhead, a "bảo lãnh" title, a validity.

    It names a contract and two companies in its body, but its title is its own kind (M15-T40).
    The bank and the companies are fictional.
    """
    b = _builder("guarantee_letter", Split.TUNING)
    b.line("NGÂN HÀNG DEMO AN BÌNH - CHI NHÁNH VÍ DỤ")
    b.line(f"Địa chỉ: {corpus.address(rng)}")
    b.line("BẢO LÃNH THỰC HIỆN HỢP ĐỒNG")
    b.line(f"Số: {contract_number(rng, 2026, 'BL-DEMO')}")
    b.line(f"Thành phố Ví Dụ, {_date_line(rng)}.")
    b.line(f"Kính gửi: {corpus.company_name(rng)}.")
    number = contract_number(rng, 2026, "HĐ-XD")
    b.line(f"Căn cứ hợp đồng số {number} giữa chủ đầu tư và nhà thầu đã ký kết.")
    b.line(
        f"Ngân hàng chúng tôi bảo lãnh cho {corpus.company_name(rng)}, sau đây gọi là Nhà thầu, "
        f"thực hiện đúng hợp đồng số {number}."
    )
    amount = random_vnd(rng, 20_000_000, 90_000_000)
    b.line(f"Số tiền bảo lãnh: {vnd_text(amount, 'đồng')}.")
    b.line(f"Bảo lãnh này có hiệu lực trong 150 ngày kể từ ngày {_short_date(rng)}.")
    for clause in pick_clauses(rng, 6):
        b.line(clause)
    b.line("Ngân hàng cam kết thanh toán trong vòng bảy ngày khi nhận được yêu cầu hợp lệ.")
    b.line(f"Đại diện ngân hàng: {corpus.person_name(rng)}.")
    return b.build()


TUNING_LOOK_ALIKES: Final[tuple[Family, ...]] = (
    Family("acceptance_minutes", Split.TUNING, acceptance_minutes),
    Family("quotation", Split.TUNING, quotation),
    Family("payment_request", Split.TUNING, payment_request),
    Family("letter", Split.TUNING, letter),
)
SECOND_LOOK_ALIKES: Final[tuple[Family, ...]] = (
    Family("liquidation_minutes", Split.TUNING, liquidation_minutes),
    Family("purchase_order", Split.TUNING, purchase_order),
)


GUARANTEE_LOOK_ALIKES: Final[tuple[Family, ...]] = (
    Family("guarantee_letter", Split.TUNING, guarantee_letter),
)
