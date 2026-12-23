"""The fictional office archive of the public pictures: what each document says.

Every company, person and amount is invented, and no tax code, phone number, account or street
address appears. A document is a list of blocks; ``showcase_docs`` turns them into PDF, Word and
scanned files. The test corpus (``shot_corpus``) is for edge cases; this one is made to be read.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

LESSOR = "Công ty TNHH Trúc Xanh Mẫu"
COMPANY = "Công ty Cổ phần Bình Minh Demo"
SUPPLIER = "Công ty TNHH Sao Mai Giả Lập"
NATION = "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM"
MOTTO = "Độc lập – Tự do – Hạnh phúc"


class Kind(StrEnum):
    """How a block is laid out."""

    CENTER = "center"
    TITLE = "title"
    HEADING = "heading"
    TEXT = "text"
    TABLE = "table"
    PAGE = "page"


@dataclass(frozen=True)
class Block:
    """One paragraph, one table (``rows``, the first is the header) or a page break."""

    kind: Kind
    text: str = ""
    rows: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Doc:
    """One document: its path in the archive (the suffix picks the format) and its blocks."""

    path: str
    blocks: tuple[Block, ...]
    scanned: bool = False


def _title(text: str) -> Block:
    return Block(Kind.TITLE, text)


def _center(text: str) -> Block:
    return Block(Kind.CENTER, text)


def _section(heading: str, *paragraphs: str) -> tuple[Block, ...]:
    return (Block(Kind.HEADING, heading), *(Block(Kind.TEXT, p) for p in paragraphs))


def _table(*rows: tuple[str, ...]) -> Block:
    return Block(Kind.TABLE, rows=rows)


PAGE = Block(Kind.PAGE)
STATE_HEADER = (_center(NATION), _center(MOTTO))

OFFICE_LEASE = Doc(
    "Hợp đồng/2025/Hợp đồng thuê văn phòng 2025.pdf",
    (
        *STATE_HEADER,
        _title("HỢP ĐỒNG THUÊ VĂN PHÒNG"),
        _center("Số: HĐ-2025/018 · Ngày ký: 15/01/2025"),
        *_section(
            "Các bên tham gia",
            f"Bên A (bên cho thuê): {LESSOR}, do bà Trần Ngọc Mai, Giám đốc, đại diện.",
            f"Bên B (bên thuê): {COMPANY}, do ông Lê Minh Quang, Giám đốc, đại diện.",
        ),
        *_section(
            "Điều 1. Đối tượng của hợp đồng",
            "Bên A cho Bên B thuê 180 m² văn phòng tại tầng 5 để làm trụ sở làm việc. "
            "Thời hạn thuê là 24 tháng, từ ngày 01/02/2025 đến hết ngày 31/01/2027.",
        ),
        *_section(
            "Điều 2. Giá thuê và thanh toán",
            "Tiền thuê được thanh toán theo quý, trong 10 ngày đầu của quý, bằng chuyển khoản.",
            "Giá thuê chưa bao gồm thuế giá trị gia tăng:",
        ),
        _table(
            ("Khoản mục", "Đơn vị", "Số tiền (VND)"),
            ("Tiền thuê văn phòng", "Tháng", "45.000.000"),
            ("Phí quản lý tòa nhà", "Tháng", "5.400.000"),
            ("Tiền đặt cọc", "Một lần", "135.000.000"),
        ),
        PAGE,
        *_section(
            "Điều 3. Quyền và nghĩa vụ của Bên A",
            "Bàn giao văn phòng đúng thời hạn, đúng hiện trạng ghi trong biên bản bàn giao.",
            "Bảo đảm điện, nước và thang máy vận hành ổn định trong giờ làm việc.",
        ),
        *_section(
            "Điều 4. Quyền và nghĩa vụ của Bên B",
            "Sử dụng văn phòng đúng mục đích và thanh toán đầy đủ, đúng hạn.",
            "Nếu chậm thanh toán quá 15 ngày, Bên B chịu lãi 0,05% mỗi ngày trên số tiền chậm trả.",
        ),
        *_section(
            "Điều 5. Chấm dứt hợp đồng",
            "Bên muốn chấm dứt hợp đồng trước hạn phải báo trước bằng văn bản ít nhất 60 ngày.",
            "Hợp đồng được lập thành 04 bản có giá trị như nhau, mỗi bên giữ 02 bản.",
        ),
    ),
)

EQUIPMENT = Doc(
    "Hợp đồng/2025/Hợp đồng mua bán thiết bị.pdf",
    (
        *STATE_HEADER,
        _title("HỢP ĐỒNG MUA BÁN THIẾT BỊ"),
        _center("Số: HĐ-2025/042 · Ngày ký: 08/04/2025"),
        *_section(
            "Điều 1. Hàng hóa",
            f"{SUPPLIER} bán cho {COMPANY} các thiết bị văn phòng sau:",
        ),
        _table(
            ("Hàng hóa", "Số lượng", "Thành tiền (VND)"),
            ("Máy tính xách tay", "12", "216.000.000"),
            ("Màn hình 27 inch", "12", "54.000.000"),
            ("Máy in đa năng", "2", "17.000.000"),
        ),
        *_section(
            "Điều 2. Thanh toán",
            "Bên mua thanh toán 30% khi ký hợp đồng và 70% trong vòng 30 ngày sau khi nhận hàng.",
        ),
        *_section(
            "Điều 3. Bảo hành",
            "Thời gian bảo hành là 24 tháng kể từ ngày ký biên bản bàn giao thiết bị.",
        ),
    ),
)

ACCOUNTING_SERVICE = Doc(
    "Hợp đồng/2025/Hợp đồng dịch vụ kế toán.docx",
    (
        *STATE_HEADER,
        _title("HỢP ĐỒNG DỊCH VỤ KẾ TOÁN"),
        _center("Số: HĐ-2025/027 · Ngày ký: 03/03/2025"),
        *_section(
            "Điều 1. Nội dung dịch vụ",
            f"{SUPPLIER} thực hiện dịch vụ kế toán hằng tháng cho {COMPANY}: "
            "ghi sổ, lập tờ khai thuế và báo cáo tài chính năm.",
        ),
        *_section("Điều 2. Phí dịch vụ và thanh toán", "Phí dịch vụ theo hợp đồng như sau:"),
        _table(
            ("Dịch vụ", "Kỳ thanh toán", "Phí (VND)"),
            ("Ghi sổ kế toán", "Hằng tháng", "8.500.000"),
            ("Tờ khai thuế", "Hằng quý", "3.000.000"),
            ("Báo cáo tài chính", "Hằng năm", "15.000.000"),
        ),
        *_section(
            "Điều 3. Bảo mật",
            "Hai bên giữ bí mật số liệu kế toán trong và sau thời hạn của hợp đồng.",
        ),
    ),
)

SIGNED_ANNEX = Doc(
    "Hợp đồng/Bản ký (scan)/Phụ lục hợp đồng thuê văn phòng.pdf",
    (
        *STATE_HEADER,
        _title("PHỤ LỤC HỢP ĐỒNG"),
        _center("Kèm theo Hợp đồng số HĐ-2025/018"),
        *_section(
            "Điều 1. Nội dung điều chỉnh",
            "Hai bên thống nhất tăng diện tích thuê từ 180 m² lên 220 m² kể từ ngày 01/08/2025.",
            "Tiền thuê mới là 55.000.000 đồng mỗi tháng, thanh toán theo quý.",
        ),
        *_section(
            "Điều 2. Hiệu lực",
            "Các điều khoản khác của hợp đồng giữ nguyên. Phụ lục có hiệu lực từ ngày ký.",
        ),
        _table(
            ("ĐẠI DIỆN BÊN A", "ĐẠI DIỆN BÊN B"),
            ("(đã ký)", "(đã ký)"),
            ("Trần Ngọc Mai", "Lê Minh Quang"),
        ),
    ),
    scanned=True,
)

QUARTER_REPORT = Doc(
    "Báo cáo/Báo cáo tài chính quý 3-2025.pdf",
    (
        _center(COMPANY),
        _title("BÁO CÁO TÀI CHÍNH QUÝ 3 NĂM 2025"),
        *_section(
            "1. Kết quả kinh doanh",
            "Doanh thu quý 3 tăng 12% so với cùng kỳ, chủ yếu nhờ các hợp đồng dịch vụ mới.",
        ),
        _table(
            ("Chỉ tiêu", "Quý 2", "Quý 3"),
            ("Doanh thu", "4.120.000.000", "4.615.000.000"),
            ("Chi phí", "3.350.000.000", "3.580.000.000"),
            ("Lợi nhuận trước thuế", "770.000.000", "1.035.000.000"),
        ),
        *_section(
            "2. Công nợ",
            "Công nợ phải thu giảm còn 640.000.000 đồng; không có khoản quá hạn trên 90 ngày.",
        ),
    ),
)

ENGLISH_REPORT = Doc(
    "Báo cáo/Quarterly report Q3 2025.pdf",
    (
        _center("Binh Minh Demo JSC"),
        _title("QUARTERLY REPORT · Q3 2025"),
        *_section(
            "Summary",
            "Revenue grew 12% year on year. All supplier payment terms were met.",
        ),
        *_section(
            "Payment terms",
            "Customers pay within 30 days of the invoice date. Two reminders were sent in Q3.",
        ),
    ),
)

SPENDING_RULES = Doc(
    "Quy chế/Quy chế chi tiêu nội bộ.pdf",
    (
        _center(COMPANY),
        _title("QUY CHẾ CHI TIÊU NỘI BỘ"),
        *_section(
            "Điều 1. Thẩm quyền phê duyệt",
            "Khoản chi trên 20.000.000 đồng phải có hợp đồng và được Giám đốc phê duyệt.",
        ),
        *_section(
            "Điều 2. Hồ sơ thanh toán",
            "Hồ sơ gồm giấy đề nghị thanh toán, hóa đơn và biên bản nghiệm thu.",
        ),
    ),
)

MINUTES = Doc(
    "Biên bản/Biên bản họp tháng 10-2025.docx",
    (
        _center(COMPANY),
        _title("BIÊN BẢN HỌP THÁNG 10/2025"),
        *_section(
            "Nội dung",
            "Phòng Kế toán báo cáo tiến độ thanh toán cho nhà cung cấp trong tháng.",
            "Phòng Hành chính rà soát các dịch vụ hết hạn trong quý 1 năm 2026.",
        ),
        *_section("Kết luận", "Gia hạn dịch vụ bảo trì trước ngày 30/11/2025."),
    ),
)

PAYMENT_REQUEST = Doc(
    "Công văn/Công văn đề nghị thanh toán.docx",
    (
        _center(SUPPLIER),
        _title("CÔNG VĂN ĐỀ NGHỊ THANH TOÁN"),
        *_section(
            "Kính gửi: Phòng Kế toán",
            "Căn cứ hợp đồng số HĐ-2025/042, đề nghị Quý công ty thanh toán đợt 2.",
            "Số tiền: 200.900.000 đồng. Hạn thanh toán: 15/06/2025.",
        ),
    ),
)

DOCS = (
    OFFICE_LEASE,
    EQUIPMENT,
    ACCOUNTING_SERVICE,
    SIGNED_ANNEX,
    QUARTER_REPORT,
    ENGLISH_REPORT,
    SPENDING_RULES,
    MINUTES,
    PAYMENT_REQUEST,
)

LEDGER_PATH = "Kế toán/Theo dõi công nợ 2025.xlsx"
LEDGER_ROWS: tuple[tuple[object, ...], ...] = (
    ("Khách hàng", "Nội dung", "Phải thu (VND)", "Tình trạng"),
    (LESSOR, "Đặt cọc thuê văn phòng", 135_000_000, "Đang giữ"),
    (SUPPLIER, "Thanh toán đợt 2 mua thiết bị", 200_900_000, "Đã thanh toán"),
)
