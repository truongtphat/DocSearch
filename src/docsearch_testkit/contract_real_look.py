"""Look-alikes of the realistic tuning set (M15-T46): papers beside a contract, with no fields.

Each one names a contract in its text and looks like one (parties in blocks, numbered articles,
a date, an amount), but it is not a contract: its ``doc_type`` is None and it has no fields.
Tax codes are fictional and fail the checksum.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    add_article,
    add_national_header,
    contract_number,
    random_date,
    random_vnd,
    vnd_text,
    written_date,
)
from docsearch_testkit.field_truth import Split

HANDOVER_ITEMS: Final[tuple[str, ...]] = (
    "Máy phát điện dự phòng 150 kVA",
    "Bộ tủ điều khiển trung tâm",
    "Hệ thống camera quan sát, 16 kênh",
    "Xe nâng điện tải trọng 2,5 tấn",
)


def _party_block(builder: DraftBuilder, rng: random.Random, role: str) -> None:
    """A party in plain lines: role, name, tax code (fails the checksum), address."""
    builder.line(f"{role}:")
    builder.line(corpus.company_name(rng))
    builder.line(f"Mã số thuế: {corpus.spaced_mst(corpus.fake_mst(rng))}")
    builder.line(f"Địa chỉ: {corpus.address(rng)}")


def handover_minutes(rng: random.Random) -> Draft:
    """Minutes of handover of equipment under a contract: two blocks, articles, a list."""
    b = DraftBuilder("real_look_handover", Split.TUNING, None)
    add_national_header(b)
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐMB-BG")
    b.line("BIÊN BẢN BÀN GIAO TÀI SẢN THEO HỢP ĐỒNG")
    b.line(f"Thực hiện theo hợp đồng số {number} đã ký giữa hai bên.")
    b.line(f"Thành phố Ví Dụ, ngày {written_date(signed, long_form=False).text}.")
    b.line("Hôm nay, các bên cùng kiểm đếm và bàn giao thiết bị theo danh mục dưới đây.")
    _party_block(b, rng, "BÊN GIAO")
    _party_block(b, rng, "BÊN NHẬN")
    add_article(b, 1, "Danh mục tài sản bàn giao")
    for position, item in enumerate(rng.sample(HANDOVER_ITEMS, 3), start=1):
        b.line(f"{position}. {item}: {rng.randint(1, 4)} chiếc, tình trạng đã kiểm tra.")
    add_article(b, 2, "Giá trị ghi sổ")
    value = random_vnd(rng, 90_000_000, 260_000_000)
    b.line(f"Giá trị ghi sổ của tài sản bàn giao là {vnd_text(value, 'đồng')}.")
    add_article(b, 3, "Hiệu lực")
    b.line("Biên bản có hiệu lực kể từ ngày ký và được lập thành hai bản có giá trị như nhau.")
    b.line("ĐẠI DIỆN BÊN GIAO\n(Ký và ghi rõ họ tên)")
    b.line("ĐẠI DIỆN BÊN NHẬN\n(Ký và ghi rõ họ tên)")
    return b.build()


def extension_notice(rng: random.Random) -> Draft:
    """A notice that extends a contract: a letter from a company, no parties in blocks."""
    b = DraftBuilder("real_look_extension", Split.TUNING, None)
    b.line(corpus.company_name(rng).upper())
    b.line(f"Số: {rng.randint(10, 99)}/TB-VD")
    signed = random_date(rng, CONTRACT_YEARS)
    b.line(f"Thành phố Ví Dụ, {written_date(signed, long_form=True).text}.")
    b.line("THÔNG BÁO GIA HẠN HỢP ĐỒNG")
    number = contract_number(rng, signed.year - 1, "HĐDV-GH")
    signed_short = written_date(signed, long_form=False).text
    b.line(f"Kính gửi: {corpus.company_name(rng)}.")
    b.line(f"Căn cứ hợp đồng dịch vụ số {number} đã ký ngày {signed_short}.")
    b.line(
        "Nay chúng tôi thông báo gia hạn thêm chín mươi (90) ngày cho hợp đồng nêu trên, để hoàn "
        "thành các hạng mục còn lại."
    )
    value = random_vnd(rng, 40_000_000, 90_000_000)
    b.line(f"Giá trị hợp đồng không thay đổi, vẫn là {vnd_text(value, 'đồng')}.")
    b.line("Mọi điều khoản khác của hợp đồng vẫn giữ nguyên hiệu lực.")
    b.line(
        "Thời gian gia hạn được tính từ ngày hết hạn cũ của hợp đồng. Trong thời gian gia hạn, hai "
        "bên tiếp tục thực hiện các nghĩa vụ đã cam kết."
    )
    b.line(
        "Đề nghị quý đơn vị cử người phối hợp để hoàn tất biên bản nghiệm thu các hạng mục còn "
        "lại trước ngày hết hạn gia hạn."
    )
    b.line("Mọi thắc mắc xin liên hệ bộ phận hành chính của công ty trong giờ làm việc.")
    b.line("Trân trọng thông báo.")
    b.line(f"GIÁM ĐỐC {corpus.person_name(rng).upper()}")
    b.line("Nơi nhận:")
    b.line("- Như trên;")
    b.line("- Bộ phận kế toán;")
    b.line("- Lưu: VT.")
    return b.build()


def debt_confirmation(rng: random.Random) -> Draft:
    """A confirmation of the balance owed under a contract, with two blocks and articles."""
    b = DraftBuilder("real_look_debt", Split.TUNING, None)
    add_national_header(b)
    b.line("XÁC NHẬN CÔNG NỢ")
    signed = random_date(rng, CONTRACT_YEARS)
    number = contract_number(rng, signed.year, "HĐMB-CN")
    b.line(f"Căn cứ hợp đồng mua bán số {number} và các biên bản đối chiếu đã ký.")
    today = written_date(signed, long_form=True).text
    b.line(f"Hôm nay, {today}, các bên xác nhận công nợ như sau.")
    _party_block(b, rng, "BÊN A (BÊN BÁN)")
    _party_block(b, rng, "BÊN B (BÊN MUA)")
    add_article(b, 1, "Số dư công nợ")
    balance = random_vnd(rng, 30_000_000, 140_000_000)
    b.line(f"Số tiền bên B còn nợ tính đến ngày xác nhận là {vnd_text(balance, 'đồng')}.")
    add_article(b, 2, "Cam kết thanh toán")
    b.line("Bên B cam kết thanh toán toàn bộ số dư trong vòng bốn mươi lăm ngày kể từ ngày ký.")
    b.line("Nếu quá hạn, bên B chịu lãi chậm trả theo mức lãi suất do hai bên thống nhất.")
    add_article(b, 3, "Hiệu lực")
    b.line("Biên bản xác nhận có chữ ký của hai bên và được lập thành hai bản.")
    b.line("ĐẠI DIỆN BÊN A\n(Ký và ghi rõ họ tên)")
    b.line("ĐẠI DIỆN BÊN B\n(Ký và ghi rõ họ tên)")
    return b.build()


LOOK_ALIKES: Final[tuple[tuple[str, Callable[[random.Random], Draft]], ...]] = (
    ("real_look_handover", handover_minutes),
    ("real_look_extension", extension_notice),
    ("real_look_debt", debt_confirmation),
)
