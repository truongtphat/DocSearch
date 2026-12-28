"""Shared text of the held-out contracts (M15-T43): clauses by topic, closings and notes.

Every clause is filed under the topic of the article it is printed in, so a heading such as
"Bảo mật" is followed by confidentiality text and never by a rule on force majeure. No sentence
names a party role the document may lack: "bên thuê" appears only in the lease topic, which only
the rental contract uses. Clauses are picked in a seeded order, so two documents of one family
differ. The gate contracts use their own pool (``contract_gate_clauses``).
"""

from __future__ import annotations

import random
from typing import Final

VI_TOPICS: Final[dict[str, tuple[str, ...]]] = {
    "delivery": ("Hàng hóa được giao kèm phiếu đóng gói và giấy chứng nhận xuất xứ.",),
    "general": (
        "Hợp đồng được điều chỉnh bởi pháp luật Việt Nam; các nội dung không được quy định tại "
        "đây áp dụng theo quy định của pháp luật hiện hành.",
        "Hợp đồng gồm các điều khoản và các phụ lục đính kèm; phụ lục là một phần không tách rời "
        "và có hiệu lực như hợp đồng.",
        "Hai bên thông báo cho nhau bằng văn bản về mọi thay đổi địa chỉ, người đại diện và số "
        "tài khoản trong vòng ba ngày làm việc.",
        "Mọi chi phí phát sinh ngoài phạm vi đã thỏa thuận chỉ được thanh toán khi có văn bản "
        "chấp thuận trước của bên chịu chi phí.",
    ),
    "dispute": (
        "Trường hợp có tranh chấp, các bên ưu tiên hòa giải trong vòng ba mươi ngày; nếu không "
        "thành thì đưa vụ việc ra Tòa án nhân dân có thẩm quyền.",
    ),
    "force": (
        "Khi một bên gặp sự kiện bất khả kháng, bên đó phải thông báo trong vòng bảy ngày và "
        "không phải chịu phạt về việc chậm thực hiện trong thời gian đó.",
        "Trường hợp bất khả kháng kéo dài quá sáu mươi ngày, mỗi bên đều có thể chấm dứt hợp "
        "đồng mà không phải bồi thường.",
    ),
    "confidential": (
        "Các bên giữ bí mật thông tin về khách hàng, giá cả và kế hoạch kinh doanh của nhau "
        "trong suốt thời gian hợp đồng và ba năm sau khi chấm dứt.",
        "Thông tin về giá, chiết khấu và chính sách bán hàng là bí mật thương mại; mỗi bên bảo "
        "quản cẩn thận các tài liệu liên quan.",
    ),
    "notice": (
        "Thông báo chính thức được gửi bằng thư bảo đảm hoặc giao trực tiếp tới địa chỉ đã ghi "
        "trong hợp đồng.",
        "Thông báo gửi bằng bưu điện được xem là đã nhận sau năm ngày làm việc kể từ ngày gửi, "
        "trừ khi có xác nhận đã nhận sớm hơn.",
    ),
    "records": (
        "Các bên có trách nhiệm lưu giữ chứng từ, hóa đơn và biên bản liên quan đến hợp đồng "
        "trong thời hạn theo quy định của pháp luật.",
        "Các bên ghi nhật ký công việc cho từng lần làm việc, có chữ ký xác nhận của đại diện "
        "hai bên.",
    ),
    "amend": (
        "Phụ lục và văn bản sửa đổi là một phần không tách rời; khi có mâu thuẫn, nội dung của "
        "văn bản lập sau cùng có hiệu lực.",
        "Các bên không được thay đổi nội dung đã thỏa thuận khi chưa có sự đồng ý trước bằng văn "
        "bản.",
    ),
    "termination": (
        "Khi chấm dứt hợp đồng, các bên đối chiếu công nợ, hoàn trả tài sản và tài liệu của nhau "
        "trong vòng mười lăm ngày.",
        "Bên nào vi phạm nghĩa vụ phải thông báo ngay cho bên kia và phối hợp khắc phục hậu quả "
        "trong thời hạn hai bên thống nhất.",
        "Nếu một bên không còn đủ giấy phép hoạt động, bên còn lại được tạm ngừng thực hiện cho "
        "đến khi giấy phép được cấp lại.",
    ),
    "warranty": (
        "Trong thời gian bảo hành, bên có lỗi sửa chữa hoặc thay thế linh kiện bị lỗi, không "
        "tính thêm chi phí.",
        "Hàng không đạt kiểm tra đầu vào được trả lại trong vòng mười bốn ngày và được thay thế "
        "hoặc điều chỉnh giá trị tương ứng.",
    ),
    "acceptance": (
        "Khi kết quả không đạt yêu cầu kỹ thuật, các bên có quyền từ chối nghiệm thu và phải nêu "
        "rõ lý do bằng văn bản.",
        "Biên bản nghiệm thu từng giai đoạn là căn cứ xác định khối lượng công việc đã hoàn "
        "thành và số tiền được thanh toán.",
        "Tài sản đã giao phải được kiểm tra trong vòng năm ngày làm việc và mọi thiếu hụt phải "
        "được thông báo bằng văn bản.",
    ),
    "insurance": (
        "Thiết bị và công việc thực hiện trong thời gian hợp đồng có hiệu lực phải được bảo hiểm "
        "trách nhiệm dân sự.",
    ),
    "safety": (
        "Hai bên cam kết tuân thủ quy định về an toàn lao động, bảo vệ môi trường và phòng cháy "
        "chữa cháy tại địa điểm thực hiện.",
        "Mỗi bên bố trí người giám sát tại địa điểm làm việc và chịu trách nhiệm về an toàn của "
        "người lao động do mình quản lý.",
        "Khi phát hiện sự cố có nguy cơ gây thiệt hại, bên phát hiện phải dừng công việc, báo "
        "ngay cho bên kia và lập biên bản ghi nhận hiện trạng.",
    ),
    "subcontract": (
        "Không bên nào được chuyển giao toàn bộ hoặc một phần công việc cho bên thứ ba khi chưa "
        "có sự đồng ý bằng văn bản của bên kia.",
    ),
    "lease": (
        "Bên thuê có trách nhiệm sử dụng tài sản đúng công dụng, giữ gìn, không tự ý cải tạo "
        "hoặc cho bên khác thuê lại.",
        "Trong thời gian thuê, bên cho thuê chịu trách nhiệm bảo dưỡng định kỳ thiết bị theo "
        "hướng dẫn của nhà sản xuất.",
    ),
}

EN_TOPICS: Final[dict[str, tuple[str, ...]]] = {
    "delivery": (
        "The goods shall be delivered with the packing list and the certificate of origin.",
    ),
    "acceptance": (
        "The goods shall be inspected within five working days after delivery, and any shortfall "
        "notified in writing.",
    ),
    "warranty": (
        "The goods conform to their specifications and are warranted against defects in "
        "materials and workmanship for the warranty period.",
    ),
    "confidential": (
        "Each party shall keep the other party's business information confidential during this "
        "Agreement and for two years after it ends.",
    ),
    "force": (
        "A force majeure event suspends the obligations it affects for as long as the event lasts.",
    ),
    "dispute": (
        "Any dispute shall be settled by negotiation first and, failing that, by the competent "
        "court at the place of the defendant.",
    ),
    "notice": ("Notices shall be given in writing to the addresses stated in this Agreement.",),
    "amend": (
        "This Agreement may be amended only by a written addendum signed by authorised "
        "representatives of both parties.",
    ),
    "records": (
        "Each party shall keep stock and payment records for each product and report stock "
        "levels at the end of every month.",
    ),
}

VI_CLOSING: Final = (
    "Hợp đồng này được lập thành hai bản bằng tiếng Việt, có giá trị pháp lý như nhau; mỗi bên giữ "
    "một bản."
)
BILINGUAL_CLOSING: Final = (
    "Hợp đồng được lập bằng tiếng Việt và tiếng Anh; khi có mâu thuẫn, bản tiếng Việt có hiệu lực."
)
BILINGUAL_NOTE: Final = "(Ký và ghi rõ họ tên / Signature and full name)"
VI_NOTE: Final = "(Ký, ghi rõ họ tên và đóng dấu)"

GENERAL_TOPICS: Final[tuple[str, ...]] = ("general", "dispute", "force", "notice", "amend")


def pick_topics(rng: random.Random, topics: tuple[str, ...], count: int) -> tuple[str, ...]:
    """``count`` distinct Vietnamese clauses of the given topics, in a seeded order."""
    pool = tuple(clause for topic in topics for clause in VI_TOPICS[topic])
    return tuple(rng.sample(pool, count))


def pick_en_topic(rng: random.Random, topic: str) -> str:
    """One English clause of the given topic, chosen in a seeded way."""
    return rng.choice(EN_TOPICS[topic])
