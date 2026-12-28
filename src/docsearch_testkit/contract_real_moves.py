"""Transport contracts of the realistic tuning set (M15-T46): a container and a road contract.

Each family shows the features its tags name in ``contract_real_families.REAL_TAGS``. Names,
addresses and tax codes come from ``corpus`` (fictional); numbers and dates are seeded.
"""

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
    other_company,
    payment_line,
    priced_lines,
    title_line,
    value_labelled,
    value_sentence,
)
from docsearch_testkit.contract_real_sign import sign_off
from docsearch_testkit.field_truth import Split

CONTAINERS: Final[tuple[str, ...]] = (
    "Container 20 feet hàng khô",
    "Container 40 feet hàng khô",
    "Container 40 feet hàng lạnh",
)


def real_transport_container(rng: random.Random) -> Draft:
    """Container transport: national heading, number on the left, unit freight, deposit."""
    b = DraftBuilder("real_transport_container", Split.TUNING, CONTRACT)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐVT-CT"))
    dated_line(b, signed, "Thành phố Ví Dụ, {date}.", long_form=True)
    title_line(b, "HỢP ĐỒNG VẬN TẢI CONTAINER")
    tariff = days_before(rng, signed, 60, 300)
    basis_lines(
        b,
        (
            "Bộ luật Hàng hải số 95/2015/QH13 ngày 25 tháng 11 năm 2015",
            "Luật Thương mại số 36/2005/QH11 ngày 14 tháng 6 năm 2005",
            "Giấy chứng nhận đăng ký doanh nghiệp số 9015/GCN-ĐKKD cấp cho Bên B",
            f"lịch vận chuyển container năm {signed.year} đã được hai bên xác nhận",
            f"bảng giá cước container áp dụng từ {long_date(tariff)}",
        ),
    )
    shipper = corpus.company_name(rng)
    party_a = Party(
        letter="A",
        role="BÊN GỬI HÀNG",
        name=shipper,
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN VẬN TẢI",
        name=other_company(rng, shipper),
        tax=corpus.spaced_mst(corpus.fake_mst(rng)),
        address=corpus.address(rng),
        index=1,
        heading="bracket_role",
        name_at="split",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Đối tượng vận chuyển")
    b.line("Bên B vận chuyển các container hàng của bên A từ kho đến cảng theo lệnh giao hàng.")
    lines, total = priced_lines(rng, CONTAINERS, 3, "chuyến")
    for line in lines:
        b.line(line)
    add_article(b, 2, "Cước và thanh toán")
    value_labelled(b, "Tổng cước vận chuyển", total)
    payment_line(
        b,
        "Bên A thanh toán cước trong vòng 20 ngày kể từ ngày nhận hóa đơn và chứng từ giao nhận "
        "hợp lệ.",
    )
    b.line(
        "Bên A đặt cọc 15% cước để giữ chỗ; khoản này không phải là thanh toán và được trừ khi "
        "quyết toán. Giao hàng chậm bị phạt 0,5% cước mỗi ngày."
    )
    add_article(b, 3, "Giao nhận hàng hóa")
    b.line("Bên B giao container tại cảng trong vòng 10 ngày kể từ ngày nhận lệnh giao hàng.")
    duration_line(b, "Thời hạn", "đến khi giao đủ hàng theo đơn đặt vận chuyển")
    add_article(b, 4, "Trách nhiệm đối với hàng hóa")
    b.line("Bên B chịu trách nhiệm về hàng hóa từ lúc nhận container đến khi giao đủ cho bên nhận.")
    add_article(b, 5, "Điều khoản chung")
    b.line("Hợp đồng được lập thành hai bản tiếng Việt, mỗi bên giữ một bản có giá trị như nhau.")
    sign_off(b, party_a, party_b)
    return b.build()


def real_transport_road(rng: random.Random) -> Draft:
    """Road transport: a letterhead, a clause party, a licence, advance and a short delivery."""
    b = DraftBuilder("real_transport_road", Split.TUNING, CONTRACT)
    carrier = corpus.company_name(rng)
    b.line(carrier.upper())
    title_line(b, "HỢP ĐỒNG VẬN CHUYỂN HÀNG HÓA NỘI TỈNH")
    signed = random_date(rng, CONTRACT_YEARS)
    number_line(b, "Số: ", contract_number(rng, signed.year, "HĐVC-NT"))
    licence = days_before(rng, signed, 400, 2000)
    basis_lines(
        b,
        (
            "Bộ luật Dân sự số 91/2015/QH13",
            "Giấy phép kinh doanh vận tải bằng xe ô tô số 4501/GP-VT "
            f"{long_date(licence)} của Bên B",
            "nhu cầu vận chuyển hàng hóa nội tỉnh của Bên A",
        ),
    )
    dated_line(b, signed, "Hôm nay, {date}, tại Thành phố Ví Dụ, các bên gồm:", long_form=True)
    party_a = Party(
        letter="A",
        role="Bên thuê vận chuyển",
        name=corpus.company_name(rng),
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=0,
        heading="clause",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_a)
    party_b = Party(
        letter="B",
        role="BÊN VẬN CHUYỂN",
        name=carrier,
        tax=corpus.fake_mst(rng),
        address=corpus.address(rng),
        index=1,
        heading="plain_letter",
        name_at="label",
        tax_label="MST",
        representative=corpus.person_name(rng),
    )
    add_party(b, party_b)
    add_article(b, 1, "Đối tượng và tuyến vận chuyển")
    b.line(
        "Bên B vận chuyển hàng hóa của bên A trên tuyến nội tỉnh theo phiếu giao hàng hằng ngày."
    )
    add_article(b, 2, "Cước và thanh toán")
    value_sentence(b, "Cước vận chuyển trọn gói là", random_vnd(rng, 80_000_000, 150_000_000))
    payment_line(
        b,
        "Bên A tạm ứng 20% cước khi nhận xe, phần còn lại thanh toán trong vòng 05 ngày sau khi "
        "giao đủ hàng.",
    )
    add_article(b, 3, "Thời hạn hợp đồng")
    duration_line(b, "Thời hạn hợp đồng", "mười hai (12) tháng kể từ ngày ký")
    b.line("Bên B vận chuyển và giao hàng trong vòng 03 ngày kể từ ngày nhận hàng tại kho bên A.")
    add_article(b, 4, "Trách nhiệm đối với hàng hóa")
    b.line(
        "Bên B bồi thường thiệt hại đối với hàng hóa bị mất mát, hư hỏng trong quá trình "
        "vận chuyển."
    )
    add_article(b, 5, "Biên bản giao nhận")
    b.line(
        "Mỗi chuyến hàng có biên bản giao nhận ghi rõ số kiện, tình trạng bao bì và chữ ký của "
        "người nhận."
    )
    b.line(
        "Bên nhận nêu khiếu nại về số lượng hoặc hư hỏng ngay tại thời điểm nhận hàng hoặc trong "
        "vòng hai mươi bốn giờ."
    )
    add_article(b, 6, "Điều khoản chung")
    b.line("Hợp đồng này có hiệu lực kể từ ngày ký và được lập thành hai bản bằng tiếng Việt.")
    sign_off(b, party_a, party_b, names=True)
    return b.build()


TRANSPORT_CONTRACTS: Final = (
    ("real_transport_container", real_transport_container),
    ("real_transport_road", real_transport_road),
)
