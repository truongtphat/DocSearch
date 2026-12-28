"""Lease contracts of the realistic tuning set (M15-T46): office and storage."""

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
    value_labelled,
    value_sentence,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split


def real_lease_office(rng: random.Random) -> Draft:
    """Office lease: a today line, a unit price in the text, a deposit, an authority line."""
    b = DraftBuilder("real_lease_office", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐTVP"), right=True)
    title_line(b, "HỢP ĐỒNG THUÊ VĂN PHÒNG")
    mandate = days_before(rng, signed, 20, 200)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13 ngày 24 tháng 11 năm 2015",
            "Luật Kinh doanh bất động sản số 66/2014/QH13 ngày 25 tháng 11 năm 2014",
            "Giấy chứng nhận quyền sở hữu nhà số CH-0412 của Bên A",
            "nhu cầu thuê văn phòng của Bên B đã được hai bên thống nhất",
            f"Giấy ủy quyền số 05/GUQ-VP {long_date(mandate)}",
        ),
    )
    dated_line(b, signed, "Hôm nay, {date}, tại Thành phố Ví Dụ, các bên gồm:", long_form=True)
    party_a = Party(
        letter="A",
        role="BÊN CHO THUÊ",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=0,
        heading="bracket_role",
        representative=corpus.person_name(rng),
        authority=(
            f"Người ký theo Giấy ủy quyền số 05/GUQ-VP {long_date(mandate)} của người "
            "đại diện theo pháp luật."
        ),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN THUÊ",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        name_at="heading",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Đối tượng cho thuê")
    b.line(
        "Bên A cho bên B thuê văn phòng có diện tích 300 mét vuông tại tầng ba của tòa nhà, để "
        "làm trụ sở và sử dụng cho hoạt động kinh doanh."
    )
    add_article(b, 2, "Giá thuê và thanh toán")
    price = random_vnd(rng, 150_000, 200_000)
    b.line(f"Đơn giá thuê là {vnd_text(price, 'đồng')} mỗi mét vuông mỗi tháng, chưa gồm thuế.")
    value_labelled(b, "Tổng tiền thuê trong thời hạn", random_vnd(rng, 600_000_000, 900_000_000))
    payment_line(
        b,
        "Bên B thanh toán tiền thuê vào ngày 05 hằng tháng, bằng chuyển khoản vào tài khoản của "
        "bên A đã thông báo.",
    )
    add_article(b, 3, "Thời hạn thuê")
    duration_line(b, "Thời hạn thuê", "mười hai (12) tháng kể từ ngày bàn giao mặt bằng")
    add_article(b, 4, "Đặt cọc")
    b.line(
        "Tiền đặt cọc bằng hai tháng tiền thuê được hoàn trả khi bên B bàn giao lại mặt bằng đúng "
        "hiện trạng."
    )
    add_article(b, 5, "Điều khoản chung")
    b.line("Hợp đồng được lập thành hai bản tiếng Việt có giá trị pháp lý như nhau.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


def real_lease_storage(rng: random.Random) -> Draft:
    """Warehouse lease: a plain-role party, a value in a sentence, dates in short form."""
    b = DraftBuilder("real_lease_storage", Split.TUNING, CONTRACT)
    signed = random_date(rng, CONTRACT_YEARS)
    title_line(b, "HỢP ĐỒNG CHO THUÊ KHO BÃI")
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐKB-TK"))
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=False)
    registered = days_before(rng, signed, 400, 2000)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            "Luật Kinh doanh bất động sản số 66/2014/QH13",
            "Giấy chứng nhận đăng ký kinh doanh số 8844/GCN-ĐKKD "
            f"{long_date(registered)} của Bên B",
        ),
    )
    party_a = Party(
        letter="A",
        role="BÊN CHO THUÊ",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="plain_role",
        tax_label="MST",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="Bên thuê",
        name=corpus.company_name(rng),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        heading="letter_only",
        name_at="label",
        tax_label="MST",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Đối tượng cho thuê")
    b.line("Bên A cho bên B thuê kho bãi có mái che, diện tích 800 mét vuông, để chứa hàng hóa.")
    add_article(b, 2, "Giá thuê và thanh toán")
    value_sentence(b, "Tổng giá trị hợp đồng là", random_vnd(rng, 480_000_000, 720_000_000))
    payment_line(b, "Bên B thanh toán tiền thuê theo quý, trước ngày đầu tiên của mỗi quý.")
    add_article(b, 3, "Thời hạn thuê")
    start = days_after(rng, signed, 1, 30)
    period_line(
        b,
        "Thời hạn thuê",
        start,
        start + timedelta(days=729),
        long_form=False,
    )
    b.line("Bên A bàn giao kho trong vòng 07 ngày kể từ ngày ký hợp đồng này.")
    add_article(b, 4, "Trách nhiệm bảo quản")
    b.line("Bên B bảo quản hàng hóa đúng quy định và chịu trách nhiệm về hư hỏng do lỗi của mình.")
    add_article(b, 5, "Bảo hiểm và kiểm tra kho")
    b.line(
        "Bên B mua bảo hiểm cháy nổ cho hàng hóa lưu kho và nộp bản sao hợp đồng bảo hiểm cho bên "
        "A trước khi nhập kho."
    )
    b.line("Bên A được kiểm tra kho định kỳ mỗi quý sau khi báo trước ba ngày làm việc.")
    add_article(b, 6, "Điều khoản chung")
    b.line("Các bên cùng ký xác nhận vào từng trang của hợp đồng này.")
    sign_off(b, party_a, party_b)
    return b.build()


LEASE_CONTRACTS: Final = (
    ("real_lease_office", real_lease_office),
    ("real_lease_storage", real_lease_storage),
)
