"""The label grammar of the invoice reader (M15-T13, fix round 3): label forms built from parts.

A label is a phrase printed before a value. Each group below is a list of phrases (Vietnamese,
with accents as printed) and of English forms; ``_forms`` joins them: every phrase alone, with
" / English" and with " (English)" after it. Matching folds accents, so "hoá" and "hóa" are one
word. Labels are written without colons (the finder skips a colon after a label) and without
commas. Pure data built once at import; no global mutable state, no I/O.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final


def _unique(items: Iterable[str]) -> tuple[str, ...]:
    """The items without repeats, in first-seen order."""
    return tuple(dict.fromkeys(items))


def _forms(phrases: Iterable[str], english: Iterable[str] = ()) -> tuple[str, ...]:
    """Each phrase alone, then with each English form after " / " and in brackets, then the
    English forms alone."""
    eng = tuple(english)
    out: list[str] = []
    for phrase in phrases:
        out.append(phrase)
        for word in eng:
            out.append(f"{phrase} / {word}")
            out.append(f"{phrase} ({word})")
    out.extend(eng)
    return _unique(out)


def _cross(prefixes: Iterable[str], objects: Iterable[str]) -> tuple[str, ...]:
    """Every prefix before every object ("" as prefix gives the object alone)."""
    objs = tuple(objects)
    return _unique(f"{pre} {obj}".strip() for pre in prefixes for obj in objs)


def _suffixed(phrases: Iterable[str], suffixes: Iterable[str]) -> tuple[str, ...]:
    """Every phrase alone and followed by each suffix ("" is the phrase alone)."""
    return _unique(f"{phrase} {suffix}".strip() for phrase in phrases for suffix in suffixes)


# Form: "Mẫu số", the form of the invoice; the serial part of "Mẫu số - Ký hiệu" is read too.
FORM_PHRASES: Final[tuple[str, ...]] = (
    "Mẫu số",
    "Mẫu hóa đơn",
    "Mẫu số hóa đơn",
    "Ký hiệu mẫu",
    "Ký hiệu mẫu số",
    "Ký hiệu mẫu số (hóa đơn)",
    "Mẫu số - Ký hiệu",
)
FORM_ENGLISH: Final[tuple[str, ...]] = ("Form", "Form No", "Invoice form", "Template")
FORM_GRAMMAR: Final[tuple[str, ...]] = _forms(FORM_PHRASES, FORM_ENGLISH)

# Serial: "Ký hiệu" and its forms; the serial of the invoice.
SERIAL_PHRASES: Final[tuple[str, ...]] = (
    "Ký hiệu",
    "Ký hiệu hóa đơn",
    "Ký hiệu HĐ",
    "Số ký hiệu",
    "Seri",
    "Số seri",
    "Sê-ri",
)
SERIAL_ENGLISH: Final[tuple[str, ...]] = (
    "Serial",
    "Serial No",
    "Invoice series",
    "Series",
    "Symbol",
)
SERIAL_GRAMMAR: Final[tuple[str, ...]] = _forms(SERIAL_PHRASES, SERIAL_ENGLISH)

# Number: "Số" of the invoice; the words "Số" alone are also the number of an account or a
# quantity, so the blockers below take the longer labels of those.
NUMBER_PHRASES: Final[tuple[str, ...]] = (
    "Số",
    "Số HĐ",
    "Số hóa đơn",
    "Hóa đơn số",
    "Số HĐĐT",
    "Số chứng từ hóa đơn",
)
NUMBER_ENGLISH: Final[tuple[str, ...]] = ("No", "Invoice No", "Invoice number")
NUMBER_GRAMMAR: Final[tuple[str, ...]] = _forms(NUMBER_PHRASES, NUMBER_ENGLISH)
NUMBER_BLOCKER_PHRASES: Final[tuple[str, ...]] = (
    "Số tài khoản",
    "Số lượng",
    "Số tiền",
    "Số điện thoại",
    "Số lô",
    "Số CCCD",
    "Số ĐT",
    "Số tra cứu",
    "Số hợp đồng",
    "Số seri",
    "Số ký hiệu",
    "Số trang",
    "Số lần",
)

# Date: the issue date; "Ngày ký" and the other dates are blocked in ``labels``.
DATE_PHRASES: Final[tuple[str, ...]] = (
    "Ngày",
    "Ngày lập",
    "Ngày hóa đơn",
    "Ngày lập hóa đơn",
    "Ngày xuất hóa đơn",
    "Ngày phát hành",
    "Ngày tháng năm",
)
DATE_ENGLISH: Final[tuple[str, ...]] = (
    "Date",
    "Invoice date",
    "Date of issue",
    "Issue date",
    "Issued on",
    "Issued date",
)
DATE_GRAMMAR: Final[tuple[str, ...]] = _forms(DATE_PHRASES, DATE_ENGLISH)

# Parties: {head} x {role} for the seller and the buyer, then the English heads.
PARTY_HEADS: Final[tuple[str, ...]] = (
    "Đơn vị",
    "Bên",
    "Người",
    "Công ty",
    "Tổ chức",
    "Tổ chức/cá nhân",
)
SELLER_ROLES: Final[tuple[str, ...]] = (
    "bán",
    "bán hàng",
    "cung cấp",
    "cung cấp dịch vụ",
    "phát hành",
    "xuất hóa đơn",
)
BUYER_ROLES: Final[tuple[str, ...]] = (
    "mua",
    "mua hàng",
    "nhận",
    "thanh toán",
    "sử dụng dịch vụ",
)
SELLER_PHRASES: Final[tuple[str, ...]] = (
    *_cross(PARTY_HEADS, SELLER_ROLES),
    "Nhà cung cấp",
)
SELLER_ENGLISH: Final[tuple[str, ...]] = (
    "Seller",
    "Vendor",
    "Supplier",
    "From",
    "Issued by",
)
SELLER_GRAMMAR: Final[tuple[str, ...]] = _forms(SELLER_PHRASES, SELLER_ENGLISH)
BUYER_PHRASES: Final[tuple[str, ...]] = (
    *_cross(PARTY_HEADS, BUYER_ROLES),
    "Khách hàng",
    "Người nộp thuế",
)
BUYER_ENGLISH: Final[tuple[str, ...]] = (
    "Buyer",
    "Customer",
    "Client",
    "Purchaser",
    "Bill to",
    "Billed to",
    "Sold to",
)
BUYER_GRAMMAR: Final[tuple[str, ...]] = _forms(BUYER_PHRASES, BUYER_ENGLISH)
# The name labels of a party: "Tên {…}", "Name", "Company".
NAME_OBJECTS: Final[tuple[str, ...]] = (
    "đơn vị bán hàng",
    "đơn vị mua hàng",
    "đơn vị bán",
    "đơn vị mua",
    "đơn vị",
    "người bán",
    "người mua",
    "khách hàng",
    "công ty",
    "tổ chức",
)
NAME_GRAMMAR: Final[tuple[str, ...]] = (
    *_forms((f"Tên {obj}" for obj in NAME_OBJECTS), ("Company name",)),
    "Name",
    "Company",
    "Company name",
)

# Tax code: the number of the party, with the role it names itself where it does.
TAX_PHRASES: Final[tuple[str, ...]] = (
    "Mã số thuế",
    "MST",
    "Mã thuế",
    "Mã số DN",
    "Mã số doanh nghiệp",
    "MST người bán",
    "MST người mua",
    "Mã số thuế người bán",
    "Mã số thuế người mua",
    "Mã số thuế bên bán",
    "Mã số thuế bên mua",
)
TAX_ENGLISH: Final[tuple[str, ...]] = (
    "Tax code",
    "Tax ID",
    "Tax No",
    "VAT No",
    "VAT code",
    "TIN",
    "VAT registration No",
)
TAX_GRAMMAR: Final[tuple[str, ...]] = _forms(TAX_PHRASES, TAX_ENGLISH)
