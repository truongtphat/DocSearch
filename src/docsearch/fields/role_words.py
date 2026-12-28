"""Descriptive roles of a party that do not begin with "Bên" or "Người" (M15-T44).

"Chủ đầu tư (Bên A)", "Nhà thầu (Bên B)", "Khách hàng (Bên B)". One list for the kind of a document
(``doc_type``), the end of the header (``contracts.heading``) and the role headings of a party
(``finders.heading_parts``). Words are written with accents; matching folds them. Pure data.
"""

from __future__ import annotations

from typing import Final

ROLE_WORDS: Final[tuple[str, ...]] = (
    "chủ đầu tư",
    "chủ dự án",
    "nhà thầu",
    "nhà tư vấn",
    "đơn vị tư vấn",
    "đơn vị thi công",
    "đơn vị thực hiện",
    "đơn vị vận chuyển",
    "đơn vị cung cấp",
    "nhà cung cấp",
    "nhà sản xuất",
    "nhà phân phối",
    "nhà đầu tư",
    "khách hàng",
    "đại lý",
    "đối tác",
    "tổng thầu",
    "thầu phụ",
)

# English party roles, as written after a "Bên A" heading or in brackets ("(THE SELLER)"). Only
# these phrases, optionally after "the", are an English role; any other ASCII text is unknown.
ENGLISH_ROLES: Final[frozenset[str]] = frozenset(
    {
        "party",
        "seller",
        "buyer",
        "purchaser",
        "lender",
        "borrower",
        "lessor",
        "lessee",
        "landlord",
        "tenant",
        "client",
        "customer",
        "contractor",
        "subcontractor",
        "supplier",
        "vendor",
        "service provider",
        "consultant",
        "employer",
        "employee",
        "carrier",
        "shipper",
        "distributor",
        "agent",
        "principal",
        "investor",
        "owner",
        "licensor",
        "licensee",
    }
)

# Strong words of an organisation: a name that starts with one is never the end of a wrapped
# address or bank line (M15-T39).
NAME_STRONG_STARTS: Final[tuple[str, ...]] = (
    "công ty",
    "tổng công ty",
    "tập đoàn",
    "doanh nghiệp",
    "hợp tác xã",
    "bệnh viện",
    "trường",
    "ủy ban",
    "ban quản lý",
    "hộ kinh doanh",
)
