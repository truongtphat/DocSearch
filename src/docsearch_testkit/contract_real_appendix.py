"""Appendix contracts of the realistic tuning set (M15-T46): goods and service appendices."""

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
)
from docsearch_testkit.contract_real_parts import (
    Party,
    add_party,
    appendix_line,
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

GOODS: Final[tuple[str, ...]] = (
    "Dầu bôi trơn công nghiệp",
    "Găng tay bảo hộ lao động",
    "Bao bì carton năm lớp",
    "Keo dán gỗ chịu nước",
    "Vít inox các loại",
)


def real_appendix_goods(rng: random.Random) -> Draft:
    """Appendix to a sale contract: the number of the main contract is the appendix field."""
    b = DraftBuilder("real_appendix_goods", Split.TUNING, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "PL-HĐMB"))
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=False)
    title_line(b, "PHỤ LỤC HỢP ĐỒNG MUA BÁN HÀNG HÓA SỐ 02")
    parent = days_before(rng, signed, 60, 400)
    main = contract_number(rng, parent.year, "HĐMB-VT")
    minutes = days_before(rng, signed, 10, 50)
    appendix_line(b, main)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            f"Hợp đồng mua bán hàng hóa số {main} ký {long_date(parent)} giữa hai bên",
            f"Biên bản thống nhất bổ sung hàng hóa {long_date(minutes)}",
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
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN MUA",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Danh mục hàng hóa bổ sung")
    lines, total = priced_lines(rng, GOODS, 3, "thùng")
    for line in lines:
        b.line(line)
    value_table(b, total)
    add_article(b, 2, "Thanh toán và giao nhận")
    payment_line(
        b,
        "Bên B thanh toán một lần toàn bộ giá trị phụ lục trong vòng 30 ngày kể từ ngày nhận đủ "
        "hàng hóa.",
    )
    b.line("Bên A giao đủ hàng trong vòng 10 ngày kể từ ngày ký phụ lục này.")
    add_article(b, 3, "Thời hạn hiệu lực")
    start = signed + timedelta(days=1)
    period_line(
        b,
        "Phụ lục có hiệu lực",
        start,
        start + timedelta(days=364),
        long_form=False,
    )
    b.line("Hàng hóa bổ sung được bảo hành 12 tháng kể từ ngày giao.")
    add_article(b, 4, "Đổi trả và bảo hành")
    b.line(
        "Hàng bổ sung không đúng quy cách hoặc bị hư hỏng khi giao được đổi trả trong vòng bảy "
        "ngày kể từ ngày nhận; bên A chịu chi phí vận chuyển đổi trả."
    )
    b.line(
        "Bên B kiểm đếm hàng ngay khi nhận và ghi rõ tình trạng vào biên bản giao nhận có chữ ký "
        "của hai bên."
    )
    add_article(b, 5, "Điều khoản chung")
    b.line("Các điều khoản khác của hợp đồng chính không thay đổi và vẫn có hiệu lực.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


def real_appendix_service(rng: random.Random) -> Draft:
    """Appendix to a service contract: the main number is the field, instalments, warranty."""
    b = DraftBuilder("real_appendix_service", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "PL-BT"), right=True)
    title_line(b, "PHỤ LỤC HỢP ĐỒNG DỊCH VỤ BẢO TRÌ SỐ 03")
    parent = days_before(rng, signed, 200, 700)
    main = contract_number(rng, parent.year, "HĐDV-BT")
    inspection = days_before(rng, signed, 30, 150)
    agreement = days_before(rng, signed, 10, 25)
    appendix_line(b, main)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005",
            "Luật Xây dựng số 50/2014/QH13 ngày 18 tháng 6 năm 2014",
            f"hợp đồng dịch vụ số {main} ký {long_date(parent)}",
            f"biên bản kiểm tra thiết bị {long_date(inspection)}",
            f"thỏa thuận bảo trì bổ sung của hai bên {long_date(agreement)}",
        ),
    )
    dated_line(b, signed, "Hôm nay, {date}, tại Thành phố Ví Dụ, các bên gồm:", long_form=True)
    party_a = Party(
        letter="A",
        role="BÊN CUNG CẤP",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="bracket_role",
        name_at="split",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN SỬ DỤNG",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        name_at="heading",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Nội dung bảo trì bổ sung")
    b.line(
        "Bên A bảo trì định kỳ ba tháng một lần đối với các thiết bị được bổ sung theo danh "
        "sách ghi trong biên bản kiểm tra."
    )
    add_article(b, 2, "Giá trị và thanh toán")
    value_labelled(b, "Giá trị phụ lục", random_vnd(rng, 60_000_000, 150_000_000))
    payment_line(
        b,
        "Bên B thanh toán làm ba kỳ, mỗi kỳ bằng một phần ba giá trị phụ lục, trong vòng 10 ngày "
        "kể từ ngày bên A nộp biên bản nghiệm thu.",
    )
    add_article(b, 3, "Thời hạn bảo trì")
    duration_line(b, "Thời hạn phụ lục", "mười hai (12) tháng kể từ ngày ký")
    b.line(
        "Thiết bị bổ sung được bảo hành 06 tháng kể từ ngày nghiệm thu, không tính trong thời "
        "hạn bảo trì."
    )
    add_article(b, 4, "Báo cáo và nghiệm thu bảo trì")
    b.line(
        "Bên A lập báo cáo bảo trì sau mỗi quý, ghi rõ thiết bị đã kiểm tra, lỗi phát hiện và biện "
        "pháp khắc phục."
    )
    b.line(
        "Hai bên ký nghiệm thu báo cáo trong vòng năm ngày làm việc kể từ ngày nhận báo cáo; quá "
        "thời hạn mà không có ý kiến thì xem như đã nghiệm thu."
    )
    add_article(b, 5, "Điều khoản chung")
    b.line("Các điều khoản khác của hợp đồng dịch vụ bảo trì không thay đổi và vẫn có hiệu lực.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


APPENDIX_CONTRACTS: Final = (
    ("real_appendix_goods", real_appendix_goods),
    ("real_appendix_service", real_appendix_service),
)
