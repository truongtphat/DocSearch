"""Vietnamese language pack.

Fold map: đ/Đ -> d (D-004, 1:1). Tesseract code: vie. Legacy VNI / TCVN3 detection lives in
`legacy_fonts.py` (M1-T06); its converters are registered here by M4-T04, so there are none yet.
Finance rules: `,` decimal, `.` thousands, day-first dates, đ / VNĐ / đồng currency (D-024).
"""

from __future__ import annotations

from types import MappingProxyType

from docsearch.text.languages.base import DateOrder, FinanceRules, StaticLanguagePack

PACK = StaticLanguagePack(
    code="vi",
    tesseract_code="vie",
    fold_map=MappingProxyType({"đ": "d", "Đ": "d"}),
    finance=FinanceRules(
        decimal_sep=",",
        thousands_sep=".",
        date_order=DateOrder.DMY,
        date_words=("ngày", "tháng", "năm"),
        currency_words=("đồng", "VNĐ", "vnđ", "VND", "đ", "₫"),
        code_labels=(
            "MST",
            "HĐ",
            "HD",
            "Mã số thuế",
            "Ma so thue",
            "Số hóa đơn",
            "So hoa don",
            "Hóa đơn số",
            "Hoa don so",
            "Số hợp đồng",
            "So hop dong",
            "Hợp đồng số",
            "Hop dong so",
        ),
    ),
    legacy_converters=(),
)
