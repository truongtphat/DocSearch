"""Framework contracts of the realistic tuning set (M15-T46): supplies and services."""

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
    other_company,
    payment_line,
    period_line,
    title_line,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split


def real_framework_supply(rng: random.Random) -> Draft:
    """Framework contract for supplies: the value is per order, unit prices in a list."""
    b = DraftBuilder("real_framework_supply", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐK-VT"), right=True)
    title_line(b, "HỢP ĐỒNG KHUNG MUA BÁN VẬT TƯ")
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005",
            "Luật Đấu thầu số 43/2013/QH13 ngày 26 tháng 11 năm 2013",
            "Giấy chứng nhận đăng ký doanh nghiệp số 3390/GCN-ĐKKD của Bên A",
            f"kế hoạch cung ứng vật tư năm {signed.year} đã được hai bên xác nhận",
        ),
    )
    b.line("Hai bên thống nhất ký hợp đồng khung để làm căn cứ đặt hàng từng đợt:")
    party_a = Party(
        letter="A",
        role="BÊN BÁN",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=0,
        heading="plain_role",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN MUA",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        name_at="heading",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi hợp đồng khung")
    b.line(
        "Hợp đồng khung quy định các điều kiện chung để bên A cung cấp vật tư cho bên B theo "
        "từng đơn hàng."
    )
    b.line(
        "Giá trị hợp đồng: theo từng đơn hàng, mỗi đơn hàng ghi rõ số lượng, đơn giá và tổng giá "
        "trị riêng."
    )
    add_article(b, 2, "Giá và thanh toán")
    b.line(
        "Đơn giá vật tư theo bảng giá tại phụ lục 01, đã gồm chi phí vận chuyển đến kho của bên B."
    )
    payment_line(
        b,
        "Bên B thanh toán trong vòng 30 ngày kể từ ngày nhận hóa đơn hợp lệ cho từng đơn hàng "
        "đã giao đủ.",
    )
    add_article(b, 3, "Giao nhận và bảo hành")
    b.line("Bên A giao từng đơn hàng trong vòng 07 ngày kể từ ngày nhận đơn đặt hàng bằng văn bản.")
    b.line("Vật tư được bảo hành 12 tháng kể từ ngày giao, theo tiêu chuẩn của nhà sản xuất.")
    add_article(b, 4, "Thời hạn hợp đồng")
    duration_line(b, "Thời hạn hợp đồng khung", "ba (03) năm kể từ ngày ký")
    b.line("Các đơn hàng đã đặt trước ngày hết hạn vẫn được thực hiện đến khi hoàn thành.")
    add_article(b, 5, "Điều khoản chung")
    b.line("Mọi thay đổi bảng giá phải được lập thành phụ lục có chữ ký của đại diện hai bên.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


def real_framework_service(rng: random.Random) -> Draft:
    """Framework service contract: a clause party, value per order, advance and a deposit."""
    b = DraftBuilder("real_framework_service", Split.TUNING, CONTRACT)
    provider = corpus.company_name(rng)
    b.line(provider.upper())
    signed = random_date(rng, CONTRACT_YEARS)
    title_line(b, "HỢP ĐỒNG KHUNG CUNG CẤP DỊCH VỤ")
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐK-DV"))
    registered = days_before(rng, signed, 400, 2000)
    mandate = days_before(rng, signed, 20, 200)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            "Luật Thương mại số 36/2005/QH11",
            f"Giấy chứng nhận đăng ký kinh doanh số 5520/GCN-ĐKKD {long_date(registered)} "
            "của Bên B",
        ),
    )
    dated_line(b, signed, "Hôm nay, {date}, tại Thành phố Ví Dụ, các bên gồm:", long_form=True)
    party_a = Party(
        letter="A",
        role="Bên cung cấp",
        name=provider,
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="clause",
        tax_label="MST",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN SỬ DỤNG DỊCH VỤ",
        name=other_company(rng, provider),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="plain_letter",
        name_at="heading",
        tax_label="MST",
        representative=corpus.person_name(rng),
        authority=f"Người ký theo Giấy ủy quyền số 11/GUQ-VD {long_date(mandate)}.",
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi hợp đồng khung")
    b.line(
        "Hợp đồng khung quy định điều kiện chung; mỗi lần sử dụng dịch vụ, bên B lập phiếu yêu "
        "cầu gửi bên A."
    )
    b.line(
        "Giá trị của mỗi đợt dịch vụ được ghi theo từng đơn hàng trong phiếu yêu cầu, không ghi "
        "số tiền cố định trong hợp đồng khung."
    )
    add_article(b, 2, "Đơn giá và thanh toán")
    b.line(
        "Đơn giá dịch vụ theo bảng giá kèm theo hợp đồng và có thể điều chỉnh bằng văn bản của "
        "hai bên."
    )
    payment_line(
        b,
        "Bên B tạm ứng 20% giá trị mỗi đơn hàng khi đặt, phần còn lại thanh toán trong vòng 15 "
        "ngày kể từ ngày nghiệm thu.",
    )
    b.line(
        "Khoản đặt cọc 5% giá trị hợp đồng khung do hai bên thống nhất không được tính vào thanh "
        "toán và được hoàn lại khi thanh lý."
    )
    add_article(b, 3, "Thời hạn hợp đồng")
    period_line(
        b,
        "Hợp đồng khung có hiệu lực",
        signed + timedelta(days=1),
        date(signed.year + 1, 12, 31),
        long_form=False,
    )
    add_article(b, 4, "Phiếu yêu cầu và xác nhận")
    b.line(
        "Phiếu yêu cầu phải có chữ ký của người được ủy quyền và nêu rõ phạm vi, thời gian thực "
        "hiện."
    )
    b.line(
        "Bên A xác nhận phiếu yêu cầu trong vòng hai ngày làm việc; nếu không xác nhận thì phải "
        "nêu lý do bằng văn bản."
    )
    add_article(b, 5, "Điều khoản chung")
    b.line("Hợp đồng được lập thành hai bản, mỗi bên giữ một bản có giá trị như nhau.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


FRAMEWORK_CONTRACTS: Final = (
    ("real_framework_supply", real_framework_supply),
    ("real_framework_service", real_framework_service),
)
