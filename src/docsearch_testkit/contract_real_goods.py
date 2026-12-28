"""Goods contracts of the realistic tuning set (M15-T46): two sales."""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    add_article,
    add_national_header,
    contract_number,
    random_date,
    random_vnd,
)
from docsearch_testkit.contract_real_parts import (
    Party,
    add_party,
    basis_lines,
    dated_line,
    days_before,
    duration_line,
    long_date,
    number_line,
    payment_line,
    period_line,
    priced_lines,
    title_line,
    value_labelled,
    value_table,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split


def real_sale_goods(rng: random.Random) -> Draft:
    """Sale of goods: national heading, number on the right, VAT table, advance payment."""
    b = DraftBuilder("real_sale_goods", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐMB-VT"), right=True)
    title_line(b, "HỢP ĐỒNG MUA BÁN HÀNG HÓA")
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    agreed = days_before(rng, signed, 20, 120)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005",
            "Giấy chứng nhận đăng ký doanh nghiệp số 1523/GCN-ĐKKD cấp cho Bên A",
            "Giấy chứng nhận đăng ký doanh nghiệp số 0987/GCN-ĐKKD cấp cho Bên B",
            f"nhu cầu mua bán hàng hóa của hai bên đã thống nhất {long_date(agreed)}",
        ),
    )
    b.line("Hai bên thống nhất ký kết hợp đồng với các nội dung sau:")
    party_a = Party(
        letter="A",
        role="BÊN BÁN",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=0,
        representative=corpus.person_name(rng),
        bank="VD-TK-0001 tại Ngân hàng Demo An Bình",
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN MUA",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="bracket_role",
        name_at="split",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Đối tượng hợp đồng")
    b.line(
        "Bên A bán và bên B mua hàng hóa theo danh mục, số lượng và quy cách ghi trong bảng kê "
        "hàng hóa đính kèm, là một phần không tách rời của hợp đồng này."
    )
    add_article(b, 2, "Giá trị hợp đồng")
    b.line("Giá trị hợp đồng được tính theo bảng dưới đây, đơn vị tính là đồng Việt Nam.")
    value_table(b, random_vnd(rng, 300_000_000, 900_000_000))
    add_article(b, 3, "Phương thức thanh toán")
    payment_line(
        b,
        "Bên B thanh toán 30% giá trị hợp đồng bằng hình thức tạm ứng trong vòng 05 ngày kể từ "
        "ngày ký; 70% giá trị còn lại thanh toán trong vòng 30 ngày kể từ ngày bên B nhận đủ "
        "hàng hóa và hóa đơn giá trị gia tăng hợp lệ.",
    )
    add_article(b, 4, "Thời hạn hiệu lực")
    period_line(
        b,
        "Thời hạn hiệu lực hợp đồng",
        signed + timedelta(days=1),
        date(signed.year + 1, 12, 31),
        long_form=True,
    )
    add_article(b, 5, "Giao nhận và bảo hành")
    b.line(
        "Bên A giao hàng tại kho của bên B trong vòng 15 ngày kể từ ngày hợp đồng có hiệu lực "
        "và thông báo bằng văn bản trước hai ngày làm việc."
    )
    b.line(
        "Hàng hóa được bảo hành 18 tháng kể từ ngày bên B ký biên bản giao nhận; bảo hành không "
        "áp dụng cho hư hỏng do bảo quản sai quy cách."
    )
    add_article(b, 6, "Trách nhiệm do vi phạm")
    b.line(
        "Bên vi phạm nghĩa vụ phải bồi thường phần thiệt hại thực tế và trực tiếp cho bên còn "
        "lại, trên cơ sở có chứng cứ xác đáng."
    )
    add_article(b, 7, "Điều khoản thi hành")
    b.line(
        "Hợp đồng gồm sáu trang, có hiệu lực kể từ ngày ký và được lập thành bốn bản tiếng Việt, "
        "mỗi bên giữ hai bản có giá trị pháp lý như nhau."
    )
    sign_off(b, party_a, party_b, names=True)
    return b.build()


SUPPLY_ITEMS: Final[tuple[str, ...]] = (
    "Gạch men ốp tường 30x60 cm",
    "Sơn nội thất cao cấp",
    "Keo chà ron gốc xi măng",
    "Ống nhựa PVC phi 90",
)


def real_sale_supply(rng: random.Random) -> Draft:
    """Sale of goods, short form: date above the title, a clause party, unit prices."""
    b = DraftBuilder("real_sale_supply", Split.TUNING, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=False)
    title_line(b, "HỢP ĐỒNG MUA BÁN")
    number_line(b, "Số hợp đồng: ", contract_number(rng, signed.year, "HĐMB-CT"))
    registered = days_before(rng, signed, 400, 2000)
    mandate = days_before(rng, signed, 20, 200)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            "Luật Thương mại số 36/2005/QH11",
            f"Giấy chứng nhận đăng ký kinh doanh số 2201/GCN-ĐKKD {long_date(registered)} "
            "của Bên A",
        ),
    )
    party_a = Party(
        letter="A",
        role="BÊN BÁN",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="plain_letter",
        name_at="label",
        tax_label="MST",
        representative=corpus.person_name(rng),
        authority=(
            f"Người ký theo Giấy ủy quyền số 07/GUQ-VD {long_date(mandate)} của người "
            "đại diện theo pháp luật."
        ),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="Bên mua",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="clause",
        clause_form="goi_tat",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Đối tượng hợp đồng")
    b.line("Bên A bán và bên B mua các mặt hàng sau, theo số lượng và đơn giá ghi dưới đây:")
    lines, total = priced_lines(rng, SUPPLY_ITEMS, 3, "thùng")
    for line in lines:
        b.line(line)
    add_article(b, 2, "Giá trị hợp đồng")
    value_labelled(b, "Tổng giá trị hợp đồng", total)
    add_article(b, 3, "Thanh toán và đặt cọc")
    payment_line(
        b,
        "Bên B thanh toán trong vòng 45 ngày kể từ ngày nhận hóa đơn giá trị gia tăng hợp lệ do "
        "bên A phát hành.",
    )
    b.line(
        "Bên B đặt cọc 10% giá trị hợp đồng khi ký; khoản cọc không tính vào giá trị thanh toán "
        "và được hoàn lại khi hợp đồng được thanh lý."
    )
    add_article(b, 4, "Thời hạn và bảo hành")
    duration_line(b, "Thời hạn hợp đồng", "ba (03) năm kể từ ngày ký")
    b.line("Hàng hóa được bảo hành 12 tháng kể từ ngày giao, theo phiếu bảo hành của nhà sản xuất.")
    add_article(b, 5, "Điều khoản chung")
    b.line(
        "Hợp đồng được lập thành hai bản tiếng Việt có giá trị pháp lý như nhau, mỗi bên giữ "
        "một bản."
    )
    sign_off(b, party_a, party_b, names=True)
    return b.build()


GOODS_CONTRACTS: Final = (
    ("real_sale_goods", real_sale_goods),
    ("real_sale_supply", real_sale_supply),
)
