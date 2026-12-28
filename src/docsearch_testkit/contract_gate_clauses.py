"""Clauses of the replaced gate contracts (M15-T43), filed by the topic of their article.

The gate contracts rewritten in M15-T43 take their sentences from here, not from the gate
look-alike pool (``contract_gate_text``, kept byte for byte) and not from the held-out pool, so no
sentence of a gate contract is shared with a tuning or held-out family.
"""

from __future__ import annotations

import random
from typing import Final

VI_TOPICS: Final[dict[str, tuple[str, ...]]] = {
    "general": (
        "Các điều khoản chưa được nêu trong văn bản này được xử lý theo pháp luật Việt Nam hiện "
        "hành.",
        "Văn bản này là một phần của hợp đồng, mọi phụ lục lập thêm đều có hiệu lực như nhau.",
        "Các bên nhất trí rằng mọi thông tin trao đổi giữa hai bên được lập thành văn bản.",
        "Mọi chi phí ngoài phạm vi thỏa thuận chỉ được thanh toán khi có chấp thuận trước bằng "
        "văn bản.",
    ),
    "dispute": (
        "Nếu phát sinh tranh chấp, hai bên trước hết thương lượng trong thời hạn ba mươi ngày.",
        "Tranh chấp không được giải quyết qua thương lượng sẽ do Tòa án có thẩm quyền xem xét.",
    ),
    "force": (
        "Bên gặp sự kiện bất khả kháng phải báo cho bên kia trong vòng bảy ngày làm việc.",
        "Thời gian bị ảnh hưởng bởi sự kiện bất khả kháng không tính vào thời hạn thực hiện.",
    ),
    "notice": (
        "Mọi thông báo được gửi bằng văn bản đến địa chỉ đã đăng ký của mỗi bên.",
        "Thông báo bằng thư điện tử chỉ có giá trị khi có xác nhận đã nhận bằng văn bản.",
    ),
    "amend": (
        "Mọi sửa đổi có hiệu lực khi được lập thành phụ lục và ký bởi người đại diện hợp pháp "
        "của hai bên.",
        "Không bên nào được đơn phương thay đổi các nội dung đã thỏa thuận khi chưa có văn bản "
        "đồng ý.",
    ),
    "records": (
        "Các chứng từ, hóa đơn và biên bản liên quan được lưu giữ theo đúng thời hạn pháp luật "
        "quy định.",
        "Mỗi lần làm việc đều có nhật ký ghi nhận, có chữ ký của đại diện hai bên xác nhận.",
        "Báo cáo tình hình thực hiện được gửi hằng tháng, kèm bảng đối chiếu số liệu với sổ sách.",
        "Tài sản và hàng tồn kho do một bên giữ được theo dõi riêng và hoàn trả khi kết thúc.",
    ),
    "confidential": (
        "Thông tin về khách hàng, giá vốn và kế hoạch kinh doanh được giữ kín trong thời hạn hợp "
        "đồng.",
        "Bí mật kinh doanh được bảo vệ trong thời gian hai năm kể từ ngày chấm dứt hợp đồng.",
    ),
    "termination": (
        "Khi kết thúc hợp đồng, các bên đối chiếu công nợ và bàn giao lại tài sản trong vòng "
        "mười ngày.",
        "Bên nào muốn chấm dứt trước hạn phải thông báo bằng văn bản trước ba mươi ngày.",
        "Khi vi phạm nghiêm trọng, bên bị vi phạm có quyền chấm dứt sau khi đã nhắc nhở bằng văn "
        "bản.",
    ),
    "warranty": (
        "Trong thời gian bảo hành, hàng lỗi do nguyên nhân của mình được sửa chữa hoặc thay thế "
        "miễn phí.",
        "Sản phẩm không đạt kiểm tra đầu vào được trả lại và đổi mới trong vòng mười bốn ngày.",
    ),
    "acceptance": (
        "Kết quả không đạt yêu cầu kỹ thuật thì được từ chối nghiệm thu, nêu lý do bằng văn bản.",
        "Biên bản nghiệm thu từng giai đoạn xác định khối lượng đã hoàn thành làm căn cứ thanh "
        "toán.",
        "Hàng hóa đã nhận phải được kiểm tra trong năm ngày làm việc, thiếu hụt phải báo bằng "
        "văn bản.",
    ),
    "insurance": (
        "Thiết bị và công việc trong thời gian thực hiện được mua bảo hiểm trách nhiệm dân sự.",
    ),
    "safety": (
        "Hai bên tuân thủ quy định về an toàn lao động và phòng cháy chữa cháy tại nơi thực hiện.",
        "Mỗi bên cử người giám sát tại công trường và chịu trách nhiệm về an toàn của nhân viên "
        "mình.",
        "Khi có sự cố, người phát hiện phải dừng việc, báo ngay và lập biên bản hiện trạng.",
    ),
    "subcontract": (
        "Không được giao lại toàn bộ hoặc một phần công việc cho bên thứ ba nếu chưa có đồng ý "
        "bằng văn bản.",
    ),
}

EN_TOPICS: Final[dict[str, tuple[str, ...]]] = {
    "confidential": (
        "Each side keeps the other side's pricing and volume data private for three years after "
        "the end of the term.",
    ),
    "dispute": (
        "Disputes are first referred to senior representatives and, if unresolved, to "
        "arbitration in a neutral venue.",
    ),
    "notice": (
        "Written notices take effect when they reach the address given in the schedule of this "
        "agreement.",
    ),
    "force": (
        "Performance is excused while a force majeure event continues, provided the affected "
        "side gives prompt notice.",
    ),
    "amend": (
        "Changes to these terms are valid only when made in writing and signed by both sides.",
    ),
    "records": (
        "Stock and sales records are kept for each product and reported to the other side at the "
        "end of every quarter.",
    ),
}

GENERAL_TOPICS: Final[tuple[str, ...]] = ("general", "dispute", "force", "notice", "amend")


def pick_topics(rng: random.Random, topics: tuple[str, ...], count: int) -> tuple[str, ...]:
    """``count`` distinct Vietnamese gate clauses of the given topics, in a seeded order."""
    pool = tuple(clause for topic in topics for clause in VI_TOPICS[topic])
    return tuple(rng.sample(pool, count))


def pick_en_topic(rng: random.Random, topic: str) -> str:
    """One English gate clause of the given topic, chosen in a seeded way."""
    return rng.choice(EN_TOPICS[topic])
