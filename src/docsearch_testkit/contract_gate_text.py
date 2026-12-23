"""Shared text of the gate contracts (M15-T21): clause pools, closings and English dates.

Every sentence here is written for this project. Clauses are picked in a seeded order, so two
documents of one family differ. Names, addresses and tax codes still come from ``corpus``.
"""

from __future__ import annotations

import random
from datetime import date
from typing import Final

GATE_CLAUSES_VI: Final[tuple[str, ...]] = (
    "Bên được ủy quyền báo cáo tình hình thực hiện mỗi tháng, kèm bảng kê số liệu đã đối chiếu "
    "với sổ sách của hai bên.",
    "Hàng tồn kho do bên được ủy quyền giữ phải được ghi riêng, không dùng vào mục đích khác và "
    "phải hoàn trả khi chấm dứt.",
    "Hai bên cùng xác nhận số liệu vào ngày cuối cùng của mỗi quý; sai lệch quá ba phần trăm phải "
    "được giải trình bằng văn bản.",
    "Bên nào chậm thanh toán phải chịu lãi chậm trả theo mức các bên thỏa thuận, không vượt quá "
    "mức pháp luật cho phép.",
    "Quyền sở hữu nhãn hiệu, tên thương mại và tài liệu quảng cáo thuộc về bên cung cấp; bên kia "
    "chỉ được dùng trong phạm vi đã thỏa thuận.",
    "Bên được ủy quyền không được ký với bên thứ ba cam kết nào làm thay đổi nội dung đã thỏa "
    "thuận khi chưa có sự đồng ý trước bằng văn bản.",
    "Khi có tranh chấp, các bên ngồi lại thương lượng trong vòng ba mươi ngày; hết thời hạn này, "
    "vụ việc được đưa ra trọng tài thương mại.",
    "Trong trường hợp một bên không còn đủ điều kiện hoạt động theo giấy phép, bên còn lại "
    "có quyền tạm dừng thực hiện cho đến khi khắc phục xong.",
    "Thông tin về giá bán, chiết khấu và chính sách khuyến mãi là bí mật kinh doanh; mỗi bên có "
    "trách nhiệm bảo quản các tài liệu này.",
    "Biên bản đối chiếu công nợ được lập ít nhất mỗi năm một lần và là căn cứ xác định số tiền "
    "còn phải thanh toán.",
    "Thông báo gửi qua bưu điện được coi là đã nhận sau năm ngày làm việc kể từ ngày gửi, trừ khi "
    "có xác nhận sớm hơn.",
    "Nếu sự kiện bất khả kháng kéo dài quá sáu mươi ngày, một trong hai bên có quyền chấm dứt "
    "mà không phải bồi thường.",
    "Phụ lục và văn bản sửa đổi là một phần không tách rời; khi có mâu thuẫn, nội dung của văn "
    "bản lập sau cùng có hiệu lực.",
    "Các khoản thuế phát sinh từ giao dịch được xác định theo quy định hiện hành tại thời điểm "
    "lập hóa đơn và do bên được chỉ định kê khai.",
    "Bên nhận có trách nhiệm bảo quản chứng từ gốc trong thời hạn năm năm để phục vụ kiểm tra "
    "của cơ quan có thẩm quyền.",
)
GATE_CLAUSES_EN: Final[tuple[str, ...]] = (
    "The Distributor shall not sell the Products outside the Territory without the prior written "
    "consent of the Supplier.",
    "The Supplier may audit the Distributor's sales records once in each calendar year, on ten "
    "business days' written notice.",
    "Each party shall keep the pricing information exchanged under this Agreement confidential "
    "for three years after termination.",
    "A party affected by a force majeure event is excused for its duration, provided it notifies "
    "the other party within seven days.",
    "Products that fail incoming inspection may be returned within fourteen days, and the Supplier "
    "shall replace them or issue a credit note.",
    "Neither party may assign this Agreement without the written consent of the other, except to "
    "a successor of its whole business.",
    "Trademarks and marketing materials remain the property of the Supplier and may be used only "
    "as permitted in Schedule 1.",
    "Notices shall be delivered by hand, by registered post or by e-mail to the addresses stated "
    "in this Agreement.",
    "Any dispute shall first be referred to negotiation between senior representatives, and then "
    "to arbitration in a neutral venue.",
    "The Distributor shall keep stock records for each Product and report stock levels at the end "
    "of every month.",
)
GATE_CLOSING_VI: Final = (
    "Hợp đồng này được lập thành ba bản có giá trị pháp lý như nhau; mỗi bên giữ một bản và một "
    "bản được gửi cho cơ quan quản lý."
)
GATE_CLOSING_EN: Final = (
    "This Agreement is made in two original copies in English, one for each party, and both "
    "copies are equally binding."
)
EN_MONTHS: Final[tuple[str, ...]] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def pick_vi_clauses(rng: random.Random, count: int) -> tuple[str, ...]:
    """``count`` distinct Vietnamese gate clauses, in a seeded order."""
    return tuple(rng.sample(GATE_CLAUSES_VI, count))


def pick_en_clauses(rng: random.Random, count: int) -> tuple[str, ...]:
    """``count`` distinct English gate clauses, in a seeded order."""
    return tuple(rng.sample(GATE_CLAUSES_EN, count))


def english_date(value: date) -> str:
    """Write ``value`` as ``March 5, 2026``."""
    return f"{EN_MONTHS[value.month - 1]} {value.day}, {value.year}"
