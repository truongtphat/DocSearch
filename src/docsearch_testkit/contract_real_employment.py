"""Employment contracts of the realistic tuning set (M15-T46): fixed term and trial."""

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
    add_national_header,
    contract_number,
    random_date,
    random_vnd,
    vnd_text,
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
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split


def real_employment_fixed(rng: random.Random) -> Draft:
    """Fixed-term labour contract: heading with the name, a personal tax code, a penalty."""
    b = DraftBuilder("real_employment_fixed", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐLĐ-XĐ"), right=True)
    title_line(b, "HỢP ĐỒNG LAO ĐỘNG XÁC ĐỊNH THỜI HẠN")
    mandate = days_before(rng, signed, 20, 200)
    basis_lines(
        b,
        (
            "Bộ luật Lao động số 45/2019/QH14 ngày 20 tháng 11 năm 2019",
            "Nội quy lao động của Bên A đã đăng ký với cơ quan quản lý lao động",
            "nhu cầu tuyển dụng nhân viên vận hành dây chuyền của Bên A",
        ),
    )
    dated_line(b, signed, "Hôm nay, {date}, tại Thành phố Ví Dụ, các bên gồm:", long_form=True)
    party_a = Party(
        letter="A",
        role="NGƯỜI SỬ DỤNG LAO ĐỘNG",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=0,
        name_at="heading",
        representative=corpus.person_name(rng),
        authority=(
            f"Người ký theo Giấy ủy quyền số 21/GUQ-NS {long_date(mandate)} của người "
            "đại diện theo pháp luật."
        ),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="NGƯỜI LAO ĐỘNG",
        name=corpus.person_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="bracket_role",
        tax_label="Mã số thuế cá nhân",
        representative="tự mình giao kết",
        position="không có",
        person=True,
    )
    add_party(b, party_b)
    add_article(b, 1, "Công việc và địa điểm làm việc")
    b.line(
        "Bên B làm nhân viên vận hành dây chuyền sản xuất, làm việc theo ca tại địa điểm của bên A."
    )
    add_article(b, 2, "Thời hạn hợp đồng")
    duration_line(b, "Thời hạn hợp đồng", "mười hai (12) tháng")
    start = days_after(rng, signed, 1, 30)
    period_line(
        b,
        "Hợp đồng có hiệu lực",
        start,
        start + timedelta(days=364),
        long_form=True,
    )
    add_article(b, 3, "Tiền lương")
    b.line(
        "Mức lương cơ bản là 12.500.000 đồng mỗi tháng, chưa gồm phụ cấp và các khoản làm thêm "
        "giờ theo quy định."
    )
    payment_line(
        b, "Tiền lương được trả vào ngày 05 hằng tháng bằng chuyển khoản cho người lao động."
    )
    b.line(
        "Người lao động báo trước ít hơn ba mươi ngày khi nghỉ việc phải bồi thường cho người sử "
        "dụng lao động một khoản bằng nửa tháng lương."
    )
    add_article(b, 4, "Nghĩa vụ và quyền lợi")
    b.line("Người sử dụng lao động bảo đảm điều kiện an toàn lao động và đóng bảo hiểm đầy đủ.")
    add_article(b, 5, "Chấm dứt hợp đồng")
    b.line("Hợp đồng chấm dứt khi hết thời hạn hoặc khi hai bên thỏa thuận bằng văn bản.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


def real_employment_trial(rng: random.Random) -> Draft:
    """Probation contract: no date above the title, instalments of wages, a short basis list."""
    b = DraftBuilder("real_employment_trial", Split.TUNING, CONTRACT)
    title_line(b, "HỢP ĐỒNG THỬ VIỆC")
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐTV-LĐ"))
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    agreement = days_before(rng, signed, 5, 40)
    basis_lines(
        b,
        (
            "Bộ luật Lao động số 45/2019/QH14",
            f"Thỏa thuận thử việc của hai bên {long_date(agreement)}",
            "Giấy chứng nhận đăng ký doanh nghiệp số 7761/GCN-ĐKKD của Bên A",
        ),
    )
    party_a = Party(
        letter="A",
        role="NGƯỜI SỬ DỤNG LAO ĐỘNG",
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
        role="NGƯỜI LAO ĐỘNG",
        name=corpus.person_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="letter_only",
        tax_label="MST",
        representative="tự mình giao kết",
        position="không có",
        person=True,
    )
    add_party(b, party_b)
    add_article(b, 1, "Công việc thử việc")
    b.line("Bên B thử việc ở vị trí kế toán viên, báo cáo trực tiếp cho trưởng bộ phận tài chính.")
    add_article(b, 2, "Thời gian thử việc")
    duration_line(b, "Thời gian thử việc", "sáu mươi (60) ngày kể từ ngày ký")
    add_article(b, 3, "Tiền lương")
    wage = random_vnd(rng, 6_000_000, 9_000_000)
    b.line(
        f"Mức lương thử việc là {vnd_text(wage, 'đồng')} mỗi tháng, bằng 85% mức lương chính thức."
    )
    payment_line(
        b,
        "Tiền lương được trả làm hai kỳ trong tháng: kỳ một ứng 50% vào giữa tháng, kỳ hai trả "
        "phần còn lại vào ngày 05 của tháng sau.",
    )
    add_article(b, 4, "Thời gian làm việc và nghỉ phép")
    b.line(
        "Bên B làm việc tám giờ mỗi ngày, năm ngày mỗi tuần, theo nội quy của bên A trong thời "
        "gian thử việc."
    )
    b.line(
        "Trong thời gian thử việc, bên B được nghỉ phép năm theo tỷ lệ số ngày đã làm việc trong "
        "tháng."
    )
    add_article(b, 5, "Bảo mật và bàn giao")
    b.line(
        "Người lao động không được sao chép hoặc mang ra ngoài tài liệu kế toán nội bộ trong thời "
        "gian thử việc."
    )
    b.line(
        "Khi kết thúc thử việc, người lao động bàn giao lại hồ sơ, tài khoản và tài sản được giao "
        "cho người quản lý trực tiếp."
    )
    add_article(b, 6, "Điều khoản chung")
    b.line("Mỗi bên có quyền chấm dứt thử việc bằng thông báo trước ba ngày làm việc.")
    b.line("Hợp đồng được lập thành hai bản, mỗi bên giữ một bản.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


EMPLOYMENT_CONTRACTS: Final = (
    ("real_employment_fixed", real_employment_fixed),
    ("real_employment_trial", real_employment_trial),
)
