"""Label lists of the contract reader (M15-T08): every word the rules look for, in one place.

Words are written as on papers, with accents; matching folds them (see ``fields.matching``).
Each list says which field it serves. Lists are tuples: no global mutable state. Pure data.
"""

from __future__ import annotations

from typing import Final

# Title, contract number and appendix reference.
# Labels of the contract number, read in the header only (before the first party or article).
NUMBER_LABELS: Final[tuple[str, ...]] = (
    "số hợp đồng",
    "hợp đồng số",
    "số HĐLĐ",
    "số HĐ",
    "số hiệu",
    "contract no",
    "ref",
    "số",
    "No.",
)
# Labels of the number of the main contract in an appendix.
APPENDIX_REFERENCE_LABELS: Final[tuple[str, ...]] = ("hợp đồng số",)

# Signing date: a date on a line that names the signing (or a place and date line), before the
# first article. Folded phrases; see ``heading.py``.
SIGNING_PHRASES: Final[tuple[str, ...]] = (
    "hôm nay",
    "lập tại",
    "lập ngày",
    "ký ngày",
    "ký kết",
    "made on",
    "signed on",
)
# Lines of another paper (a law, an ID card, a licence, another contract) carry no signing date.
NOT_SIGNING_WORDS: Final[tuple[str, ...]] = (
    "căn cứ",
    "sinh",
    "cấp",
    "cccd",
    "cmnd",
    "giấy",
    "hết hạn",
    "đăng ký",
    "chứng nhận",
    "hợp đồng số",
    "của hợp đồng",
)

# Start and end of a period, in the passage of a period ("từ ngày ... đến ngày ...").
PERIOD_START_WORDS: Final[tuple[str, ...]] = ("từ ngày", "có hiệu lực từ ngày", "from")
PERIOD_END_WORDS: Final[tuple[str, ...]] = ("đến ngày", "kết thúc ngày", "đến hết ngày", "to")
# A line is a period passage when it names a term or a validity; a payment or a delivery is not.
PERIOD_LINE_WORDS: Final[tuple[str, ...]] = (
    "thời hạn",
    "hiệu lực",
    "kết thúc",
    "agreement",
    "term",
    "effective",
)
NOT_PERIOD_WORDS: Final[tuple[str, ...]] = (
    "thanh toán",
    "giao hàng",
    "nhận hàng",
    "bảo hành",
    "trong vòng",
    "ủy quyền",  # an authorisation gives a person's power, not the period (M15-T40)
    "giấy ủy quyền",
)

# Contract value: the labels of the amount and the words that must not stand before it.
VALUE_LABELS: Final[tuple[str, ...]] = (
    "tổng giá trị hợp đồng",
    "giá trị hợp đồng tạm tính",
    "giá trị hợp đồng",
    "tổng giá trị",
    "giá hợp đồng",
    "giá trọn gói",
    "trị giá hợp đồng",
    "phí dịch vụ",
    "tổng tiền thuê trong thời hạn",
    "tiền thuê trong thời hạn",
    "tiền thuê",
    "total contract value",
    "contract value",
    "contract price",
    "total value",
)
# Amounts with these words before them are not the contract value: deposit, advance, penalty,
# salary, unit price, VAT part, limits of liability (folded words).
NOT_VALUE_WORDS: Final[tuple[str, ...]] = (
    "dat coc",
    "tam ung",
    "phat",
    "don gia",
    "luong",
    "gia tri gia tang",
    "thue",
    "gioi han",
    "boi thuong",
    "bao hiem",
    "deposit",
    "advance",
    "penalty",
    "salary",
    "unit price",
    "vat",
    "limit",
)
# Words that may stand between a value label and its amount: "là", "bằng", "USD".
VALUE_LINK_WORDS: Final[tuple[str, ...]] = (
    "la",
    "bang",
    "usd",
    "eur",
    "vnd",
    "us$",
    "$",
    "€",
    "cua hop dong",
    "cua thoa thuan",
    "nay",
)
# A remark in brackets after a value label ("(đã bao gồm VAT)") is no word of another amount.
VALUE_REMARK_RE: Final = r"\([^()]{0,60}\)"

# Payment: the label "Thanh toán:" is matched in payment.py; an article heading that names a payment
# ("Phương thức thanh toán", "Trả lương") is a heading of the passage below it.
PAYMENT_HEADING_WORDS: Final[tuple[str, ...]] = ("thanh toán", "trả lương")
PAYMENT_MAX_CHARS: Final = 1000
# A heading with one of these names a price too: the passage then starts at its payment label.
PAYMENT_MIXED_WORDS: Final[tuple[str, ...]] = ("giá", "giá trị", "đơn giá", "chi phí")

# Parties: the letter of a party after its role ("(Bên A)") is not part of the role.
ROLE_LETTER_SUFFIX: Final = r"\s*\((?:bên|người)\s+[a-z0-9]{1,3}\)\s*$"

# Lines that end the header: a body sentence, a party, an article.
BODY_START_WORDS: Final[tuple[str, ...]] = ("căn cứ", "hôm nay")
