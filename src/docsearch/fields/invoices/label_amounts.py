"""The amount labels of the invoice reader (M15-T13, fix round 3): subtotal, VAT, total, bare total,
the amount in words, currency and the table columns. Built from parts by the helpers of
``label_grammar``. Pure data; no I/O.
"""

from __future__ import annotations

from typing import Final

from docsearch.fields.invoices.label_grammar import _cross, _forms, _suffixed

# Totals. A bare "Tổng", "Cộng" or "Total" is no label of its own: see ``BARE_TOTAL_LABELS``.
SUBTOTAL_GRAMMAR: Final[tuple[str, ...]] = (
    *_forms(
        _suffixed(
            _cross(
                ("Cộng", "Tổng", "Tổng cộng", "Tổng số"),
                ("tiền hàng", "tiền hàng hóa dịch vụ", "tiền dịch vụ", "thành tiền"),
            ),
            ("", "chưa thuế", "trước thuế", "chưa có thuế", "chưa VAT", "chưa gồm thuế GTGT"),
        ),
        ("Subtotal",),
    ),
    "Giá trị trước thuế",
    "Doanh số chưa thuế",
    "Tổng tiền chưa thuế",
    "Tổng tiền trước thuế",
    "Tổng tiền chưa có thuế GTGT",
    "Tổng tiền chưa thuế GTGT",
    "Thành tiền trước thuế",
    "Cộng hàng hóa",
    "Sub total",
    "Net amount",
    "Net total",
    "Amount before tax",
    "Amount before VAT",
    "Total before tax",
    "Total excl VAT",
)
VAT_GRAMMAR: Final[tuple[str, ...]] = (
    *_forms(
        _cross(
            ("", "Cộng", "Tổng", "Tổng cộng", "Tổng số"),
            (
                "tiền thuế",
                "thuế",
                "tiền thuế GTGT",
                "thuế GTGT",
                "tiền VAT",
                "thuế VAT",
                "thuế giá trị gia tăng",
                "tiền thuế giá trị gia tăng",
            ),
        ),
        ("VAT",),
    ),
    "VAT amount",
    "Total VAT",
    "Tax",
    "Tax amount",
)
TOTAL_GRAMMAR: Final[tuple[str, ...]] = (
    *_forms(
        _cross(
            ("Tổng", "Tổng cộng", "Tổng số", "Cộng"),
            ("thanh toán", "tiền thanh toán", "phải thanh toán", "phải trả", "đã có thuế"),
        )
        + _cross(
            ("Tổng", "Tổng cộng", "Tổng số", "Cộng"),
            ("tiền thanh toán", "sau thuế", "gồm thuế", "đã bao gồm thuế GTGT"),
        ),
        ("Total amount",),
    ),
    "Tổng cộng",
    "Tổng giá trị thanh toán",
    "Số tiền phải thanh toán",
    "Khách hàng phải trả",
    "Phải thanh toán",
    "Grand total",
    "Amount due",
    "Total payable",
    "Total incl VAT",
)
# The bare labels are a total only when the figures or the words confirm it (``totals``).
BARE_TOTAL_LABELS: Final[tuple[str, ...]] = ("Tổng", "Cộng", "Total")

# The amount in words.
WORDS_GRAMMAR: Final[tuple[str, ...]] = (
    *_forms(
        _cross(
            (
                "",
                "Số tiền",
                "Tổng tiền",
                "Tổng số tiền",
                "Thành tiền",
                "Tổng cộng",
                "Số tiền thanh toán",
            ),
            ("bằng chữ", "viết bằng chữ", "ghi bằng chữ", "đọc bằng chữ"),
        ),
        ("In words", "Amount in words", "Total in words"),
    ),
    "Say",
    "Say in words",
)

# Currency and the table columns (the heading of the item table).
CURRENCY_GRAMMAR: Final[tuple[str, ...]] = _forms(
    (
        "Đơn vị tính tiền",
        "Đơn vị tiền tệ",
        "Loại tiền tệ",
        "Loại tiền",
        "Đồng tiền thanh toán",
        "Đơn vị tiền",
        "Tiền tệ",
    ),
    ("Currency", "Payment currency"),
)
COLUMN_GRAMMAR: Final[tuple[str, ...]] = (
    "STT",
    "TT",
    "No",
    "Tên hàng hóa",
    "Tên hàng",
    "Nội dung",
    "Diễn giải",
    "Mô tả",
    "ĐVT",
    "Đơn vị tính",
    "Số lượng",
    "SL",
    "Đơn giá",
    "Thành tiền",
    "Thuế suất",
    "Tiền thuế",
    "Description",
    "Item",
    "Unit",
    "Qty",
    "Quantity",
    "Unit price",
    "Price",
    "Amount",
    "Total",
)
