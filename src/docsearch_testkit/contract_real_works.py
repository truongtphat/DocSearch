"""Works contracts of the realistic tuning set (M15-T46): repair and power installation."""

from __future__ import annotations

import random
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
    title_line,
    value_sentence,
    value_table,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split


def real_works_repair(rng: random.Random) -> Draft:
    """Repair works: national heading, a labelled name, instalments, a warranty, until done."""
    b = DraftBuilder("real_works_repair", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐTC-SC"), right=True)
    title_line(b, "HỢP ĐỒNG THI CÔNG CẢI TẠO SỬA CHỮA NHÀ XƯỞNG")
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    survey = days_before(rng, signed, 30, 200)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Xây dựng số 50/2014/QH13 ngày 18 tháng 6 năm 2014",
            "Giấy chứng nhận đăng ký doanh nghiệp số 6108/GCN-ĐKKD của Bên B",
            "hồ sơ thiết kế cải tạo nhà xưởng đã được Bên A phê duyệt",
            f"biên bản khảo sát hiện trường {long_date(survey)}",
        ),
    )
    party_a = Party(
        letter="A",
        role="CHỦ ĐẦU TƯ",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=0,
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="NHÀ THẦU",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="bracket_role",
        name_at="label",
        name_label="Tên đơn vị",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi thi công")
    b.line(
        "Bên B thực hiện cải tạo mái, nền và hệ thống thoát nước của nhà xưởng theo hồ sơ thiết "
        "kế đã phê duyệt."
    )
    add_article(b, 2, "Giá trị và thanh toán")
    value_table(b, random_vnd(rng, 400_000_000, 800_000_000))
    payment_line(
        b,
        "Bên A thanh toán theo ba đợt: 30% tạm ứng sau khi ký, 50% theo tiến độ nghiệm thu từng "
        "hạng mục, 20% còn lại khi quyết toán công trình.",
    )
    add_article(b, 3, "Thời gian thi công")
    b.line("Thời gian thi công là 60 ngày kể từ ngày bên A bàn giao mặt bằng cho bên B.")
    duration_line(
        b,
        "Thời hạn hợp đồng",
        "cho đến khi hai bên hoàn thành nghĩa vụ theo biên bản nghiệm thu",
    )
    add_article(b, 4, "Bảo hành công trình")
    b.line("Công trình được bảo hành 24 tháng kể từ ngày nghiệm thu hoàn thành.")
    add_article(b, 5, "Điều khoản chung")
    b.line("Hợp đồng được lập thành bốn bản tiếng Việt, mỗi bên giữ hai bản có giá trị như nhau.")
    sign_off(b, party_a, party_b)
    return b.build()


def real_works_power(rng: random.Random) -> Draft:
    """Electrical works: a licence in the basis, a clause party, an advance and a rest later."""
    b = DraftBuilder("real_works_power", Split.TUNING, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐTC-ĐN"))
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=False)
    title_line(b, "HỢP ĐỒNG THI CÔNG LẮP ĐẶT HỆ THỐNG ĐIỆN")
    licence = days_before(rng, signed, 400, 2000)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            f"Giấy phép hành nghề thi công điện số 0231/GP-XD {long_date(licence)} của Bên B",
            "bản vẽ thi công hệ thống điện do Bên A cung cấp",
        ),
    )
    party_a = Party(
        letter="A",
        role="BÊN GIAO THẦU",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="plain_letter",
        name_at="heading",
        tax_label="MST",
        representative=corpus.person_name(rng),
        bank="VD-TK-0003 tại Ngân hàng Demo An Bình",
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="Bên nhận thầu",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        heading="clause",
        clause_form="goi_tat",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi thi công lắp đặt")
    b.line(
        "Bên B lắp đặt tủ điện tổng, tuyến cáp động lực và hệ thống chiếu sáng theo bản vẽ đã "
        "được bên A duyệt."
    )
    add_article(b, 2, "Giá trị hợp đồng")
    value_sentence(b, "Giá trị hợp đồng là", random_vnd(rng, 250_000_000, 600_000_000))
    add_article(b, 3, "Thanh toán")
    payment_line(
        b,
        "Bên A tạm ứng 30% giá trị hợp đồng trong vòng 07 ngày kể từ ngày ký; phần còn lại thanh "
        "toán trong vòng 15 ngày sau khi nghiệm thu đưa vào sử dụng.",
    )
    add_article(b, 4, "Thời hạn thi công")
    duration_line(b, "Thời hạn thi công", "chín mươi (90) ngày kể từ ngày ký")
    add_article(b, 5, "An toàn điện")
    b.line(
        "Bên B bố trí thợ có chứng chỉ an toàn điện và chịu trách nhiệm về an toàn tại công trường."
    )
    add_article(b, 6, "Nghiệm thu và bàn giao")
    b.line(
        "Bên B tự kiểm tra cách điện và điện trở nối đất, lập biên bản thí nghiệm trước khi đề "
        "nghị nghiệm thu."
    )
    b.line(
        "Bên A nghiệm thu trong vòng năm ngày kể từ ngày nhận đề nghị và bàn giao công trình cho "
        "đơn vị sử dụng."
    )
    add_article(b, 7, "Bảo hành thi công")
    b.line(
        "Bên B bảo hành phần lắp đặt 12 tháng kể từ ngày nghiệm thu; thiết bị do bên A cung cấp "
        "được bảo hành theo tiêu chuẩn của nhà sản xuất."
    )
    b.line(
        "Mọi sửa chữa trong thời gian bảo hành được thực hiện trong vòng 48 giờ kể từ khi nhận "
        "thông báo."
    )
    sign_off(b, party_a, party_b, names=True)
    return b.build()


WORKS_CONTRACTS: Final = (
    ("real_works_repair", real_works_repair),
    ("real_works_power", real_works_power),
)
