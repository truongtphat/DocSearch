"""Service contracts of the realistic tuning set (M15-T46): IT and advertising."""

from __future__ import annotations

import random
from datetime import timedelta
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    add_article,
    contract_number,
    random_date,
    random_vnd,
)
from docsearch_testkit.contract_real_parts import (
    Party,
    add_party,
    basis_lines,
    dated_line,
    days_after,
    days_before,
    duration_line,
    long_date,
    number_line,
    payment_line,
    period_line,
    title_line,
    value_labelled,
    value_sentence,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split


def real_service_it(rng: random.Random) -> Draft:
    """IT service: letterhead, number on the left, a role-first party, a value in a sentence."""
    b = DraftBuilder("real_service_it", Split.TUNING, CONTRACT)
    provider, address = corpus.company_name(rng), corpus.address(rng)
    b.line(provider.upper())
    b.line(f"Địa chỉ: {address}")
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐDV-PM"))
    title_line(b, "HỢP ĐỒNG DỊCH VỤ VẬN HÀNH PHẦN MỀM")
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            "Luật Công nghệ thông tin số 67/2006/QH11",
            "nhu cầu vận hành hệ thống quản lý kho của bên B",
        ),
    )
    dated_line(b, signed, "Hôm nay, {date}, tại Thành phố Ví Dụ, các bên gồm:", long_form=True)
    party_a = Party(
        letter="A",
        role="Bên cung cấp dịch vụ / Service provider",
        name=provider,
        tax=corpus.fake_mst(rng),
        address=address,
        index=0,
        heading="bracket_role",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="Bên sử dụng dịch vụ",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="letter_only",
        name_at="label",
        name_label="Tên đơn vị",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi dịch vụ")
    b.line(
        "Bên A vận hành, bảo trì và hỗ trợ kỹ thuật cho hệ thống phần mềm quản lý kho của bên B "
        "theo mô tả trong phụ lục kỹ thuật."
    )
    add_article(b, 2, "Giá trị và thanh toán")
    value_sentence(b, "Giá trị hợp đồng là", random_vnd(rng, 180_000_000, 420_000_000))
    payment_line(
        b,
        "Bên B thanh toán phí dịch vụ theo từng quý, trong vòng 15 ngày kể từ ngày nhận hóa đơn "
        "giá trị gia tăng hợp lệ.",
    )
    add_article(b, 3, "Thời hạn thực hiện")
    duration_line(b, "Thời hạn thực hiện", "mười hai (12) tháng kể từ ngày ký")
    b.line("Bên A phản hồi sự cố trong vòng bốn (04) giờ làm việc kể từ khi nhận thông báo.")
    add_article(b, 4, "Bảo hành dịch vụ")
    b.line(
        "Kết quả dịch vụ được bảo hành 06 tháng kể từ ngày nghiệm thu; việc sửa lỗi trong thời "
        "gian này không tính phí."
    )
    add_article(b, 5, "Bảo mật thông tin")
    b.line(
        "Các bên giữ bí mật dữ liệu kinh doanh và tài khoản truy cập hệ thống trong suốt thời "
        "hạn hợp đồng và sau khi hợp đồng chấm dứt."
    )
    add_article(b, 6, "Điều khoản chung")
    b.line("Hợp đồng này được lập thành hai bản bằng tiếng Việt, có hiệu lực kể từ ngày ký.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


def real_service_ads(rng: random.Random) -> Draft:
    """Advertising service: date above the title, instalments, a penalty after the payment."""
    b = DraftBuilder("real_service_ads", Split.TUNING, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    title_line(b, "HỢP ĐỒNG DỊCH VỤ QUẢNG CÁO")
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐQC-VD"))
    licence = days_before(rng, signed, 400, 2000)
    plan = days_before(rng, signed, 20, 90)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Quảng cáo số 16/2012/QH13 ngày 21 tháng 6 năm 2012",
            "Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005",
            "Giấy chứng nhận đăng ký doanh nghiệp số 4417/GCN-ĐKKD "
            f"{long_date(licence)} cấp cho Bên B",
            f"kế hoạch truyền thông năm {signed.year} do bên A lập {long_date(plan)}",
        ),
    )
    party_a = Party(
        letter="A",
        role="BÊN THUÊ DỊCH VỤ",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="bracket_letter",
        name_at="heading",
        representative=corpus.person_name(rng),
    )
    party_b = Party(
        letter="B",
        role="BÊN CUNG ỨNG",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        heading="plain_role",
        name_at="split",
        tax_label="MST",
        representative=corpus.person_name(rng),
        bank="VD-TK-0002 tại Ngân hàng Demo An Bình",
    )
    add_party(b, party_a)
    add_party(b, party_b)
    add_article(b, 1, "Nội dung dịch vụ")
    b.line(
        "Bên B đăng tải, phát sóng và báo cáo kết quả chiến dịch quảng cáo theo kế hoạch truyền "
        "thông đã được bên A duyệt."
    )
    add_article(b, 2, "Giá trị và thanh toán")
    value_labelled(b, "Giá trị hợp đồng", random_vnd(rng, 90_000_000, 260_000_000))
    payment_line(
        b,
        "Bên A thanh toán thành ba đợt: đợt một 40% khi ký hợp đồng, đợt hai 30% khi chiến dịch "
        "đạt một nửa thời lượng, đợt ba 30% sau khi nghiệm thu báo cáo kết quả.",
    )
    b.line(
        "Bên B phải chịu phạt 8% giá trị phần việc chậm trễ cho mỗi tuần chậm trễ, nhưng không "
        "quá 10% giá trị hợp đồng."
    )
    add_article(b, 3, "Thời hạn thực hiện")
    start = days_after(rng, signed, 1, 30)
    period_line(
        b,
        "Thời hạn thực hiện",
        start,
        start + timedelta(days=364),
        long_form=True,
    )
    add_article(b, 4, "Sở hữu nội dung")
    b.line(
        "Nội dung sáng tạo thuộc sở hữu của bên A sau khi thanh toán đủ; bên B không được sử dụng "
        "nội dung cho mục đích khác."
    )
    add_article(b, 5, "Trách nhiệm pháp lý")
    b.line(
        "Nội dung quảng cáo phải đúng pháp luật về quảng cáo; bên nào soạn nội dung sai thì tự "
        "chịu trách nhiệm trước cơ quan nhà nước."
    )
    sign_off(b, party_a, party_b, names=True)
    return b.build()


SERVICE_CONTRACTS: Final = (
    ("real_service_it", real_service_it),
    ("real_service_ads", real_service_ads),
)
