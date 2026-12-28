"""Consulting contracts of the realistic tuning set (M15-T46)."""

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
    priced_lines,
    title_line,
    value_sentence,
    value_table,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split

STUDY_ITEMS: Final[tuple[str, ...]] = (
    "Khảo sát thị trường và đối thủ cạnh tranh",
    "Lập báo cáo tiền khả thi",
    "Thẩm định phương án tài chính",
    "Đánh giá tác động môi trường sơ bộ",
)

QUALITY_ITEMS: Final[tuple[str, ...]] = (
    "Kiểm tra hồ sơ chất lượng nhà cung cấp",
    "Đào tạo nhân viên kiểm soát chất lượng",
    "Đánh giá quy trình sản xuất hiện hành",
)


def real_consulting_invest(rng: random.Random) -> Draft:
    """Investment consulting: a bilingual heading, unit prices, a value table, until done."""
    b = DraftBuilder("real_consulting_invest", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐTV-ĐT"), right=True)
    title_line(b, "HỢP ĐỒNG TƯ VẤN ĐẦU TƯ")
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    decision = days_before(rng, signed, 150, 500)
    mandate = days_before(rng, signed, 20, 200)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Đầu tư số 61/2020/QH14 ngày 17 tháng 6 năm 2020",
            "Giấy chứng nhận đăng ký doanh nghiệp số 2290/GCN-ĐKKD cấp cho Bên B",
            "yêu cầu của Bên A về phương án đầu tư nhà máy chế biến tại tỉnh Ví Dụ",
            f"Quyết định chấp thuận chủ trương đầu tư số 1180/QĐ-UBND {long_date(decision)}",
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
        authority=(
            f"Người ký theo Giấy ủy quyền số 03/GUQ-DT {long_date(mandate)} của người "
            "đại diện theo pháp luật."
        ),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="NHÀ TƯ VẤN / CONSULTANT",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="bracket_role",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi tư vấn")
    b.line(
        "Bên B thực hiện các công việc khảo sát, lập báo cáo và thẩm định theo đề cương đã được "
        "bên A chấp thuận, gồm các hạng mục sau:"
    )
    lines, total = priced_lines(rng, STUDY_ITEMS, 3, "người-ngày")
    for line in lines:
        b.line(line)
    add_article(b, 2, "Giá trị và thanh toán")
    value_table(b, total)
    payment_line(
        b,
        "Bên A thanh toán thành hai đợt: 50% sau khi nộp báo cáo tiền khả thi, 50% sau khi nghiệm "
        "thu báo cáo cuối cùng.",
    )
    add_article(b, 3, "Thời hạn thực hiện")
    duration_line(
        b,
        "Thời hạn",
        "cho đến khi hoàn thành báo cáo cuối cùng và hai bên ký biên bản nghiệm thu",
    )
    add_article(b, 4, "Trách nhiệm của các bên")
    b.line("Bên B chịu trách nhiệm về tính chính xác của số liệu và phương pháp tính toán.")
    b.line("Bên A cung cấp đầy đủ tài liệu, số liệu và điều kiện làm việc cho bên B.")
    add_article(b, 5, "Điều khoản chung")
    b.line("Hợp đồng này có hiệu lực kể từ ngày ký và được lập thành bốn bản bằng tiếng Việt.")
    sign_off(b, party_a, party_b)
    return b.build()


def real_consulting_quality(rng: random.Random) -> Draft:
    """Quality consulting: a letterhead, number and date above the title, a plain-letter pair."""
    b = DraftBuilder("real_consulting_quality", Split.TUNING, CONTRACT)
    consultant = corpus.company_name(rng)
    b.line(consultant.upper())
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐTV-CL"))
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=False)
    title_line(b, "HỢP ĐỒNG TƯ VẤN QUẢN LÝ CHẤT LƯỢNG")
    letter = days_before(rng, signed, 10, 90)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            "Luật Chất lượng sản phẩm, hàng hóa số 05/2007/QH12",
            f"nhu cầu tư vấn đã được hai bên xác nhận bằng thư {long_date(letter)}",
        ),
    )
    party_a = Party(
        letter="A",
        role="BÊN THUÊ TƯ VẤN",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="plain_letter",
        name_at="label",
        tax_label="MST",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="ĐƠN VỊ TƯ VẤN",
        name=consultant,
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        heading="plain_role",
        tax_label="MST",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Phạm vi công việc")
    b.line("Bên B rà soát hệ thống quản lý chất lượng của bên A và đề xuất các hạng mục sau:")
    lines, total = priced_lines(rng, QUALITY_ITEMS, 3, "ngày công")
    for line in lines:
        b.line(line)
    add_article(b, 2, "Giá trị và thanh toán")
    value_sentence(b, "Giá trị hợp đồng là", total)
    payment_line(
        b,
        "Bên A thanh toán trong vòng 30 ngày kể từ ngày nhận hóa đơn hợp lệ và biên bản nghiệm "
        "thu từng giai đoạn.",
    )
    add_article(b, 3, "Thời hạn và bảo hành")
    duration_line(b, "Thời hạn thực hiện", "sáu (06) tháng kể từ ngày ký")
    b.line("Bên B nộp báo cáo trong vòng 30 ngày kể từ ngày bắt đầu thực hiện mỗi giai đoạn.")
    b.line("Kết quả tư vấn được bảo đảm 12 tháng kể từ ngày nghiệm thu.")
    add_article(b, 4, "Điều khoản chung")
    b.line("Các bên giữ bí mật hồ sơ chất lượng và tài liệu nội bộ trong thời hạn hợp đồng.")
    sign_off(b, party_a, party_b, names=False)
    return b.build()


CONSULTING_CONTRACTS: Final = (
    ("real_consulting_invest", real_consulting_invest),
    ("real_consulting_quality", real_consulting_quality),
)
