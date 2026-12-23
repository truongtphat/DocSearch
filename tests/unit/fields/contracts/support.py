"""Helpers of the contract reader tests (M15-T08): hand-made fictional papers, no real data.

Every name, address and tax code here is invented. Tax codes fail the official check digit on
purpose (see CLAUDE.md, "Test data is synthetic"). ``read_fields`` runs the reader on the pages
given; ``by_name`` picks one field of a result.
"""

from __future__ import annotations

from docsearch.domain.document_fields import ReadField, RecordSource
from docsearch.domain.document_lists import PARTY_NAME, PARTY_ROLE, PARTY_TAX_CODE
from docsearch.fields.base import DocumentText, PageText
from docsearch.fields.contracts import ContractReader

TITLE_SALE: str = "HỢP ĐỒNG MUA BÁN HÀNG HÓA"
TAX_SELLER: str = "1234567890"  # fails the check digit on purpose
TAX_BUYER: str = "2345678901"  # fails the check digit on purpose

SALE_HEADER: tuple[str, ...] = (
    "CỘNG HÒA XÃ HỘI CHỦ NGHĨA VIỆT NAM",
    "Độc lập - Tự do - Hạnh phúc",
    TITLE_SALE,
    "Số: 12/2026/HĐMB-DEMO",
    "Thành phố Ví Dụ, ngày 05 tháng 3 năm 2026.",
    "Căn cứ Bộ luật Dân sự, các bên thống nhất ký hợp đồng.",
)
SALE_PARTIES: tuple[str, ...] = (
    "BÊN BÁN:",
    "Công ty TNHH Demo An Bình",
    f"Mã số thuế: {TAX_SELLER}",
    "Địa chỉ: Số 1 Đường Ví Dụ",
    "BÊN MUA:",
    "Công ty Cổ phần Demo Sao Mai",
    f"Mã số thuế: {TAX_BUYER}",
    "Địa chỉ: Số 2 Đường Ví Dụ",
)
SALE_BODY: tuple[str, ...] = (
    "Điều 1. Đối tượng",
    "Tổng giá trị hợp đồng là 100.000.000 đồng (Bằng chữ: Một trăm triệu đồng).",
    "Thời hạn hiệu lực: từ ngày 06/03/2026 đến ngày 05/03/2027.",
    "Thanh toán: Bên mua thanh toán một lần trong vòng 30 ngày kể từ ngày nhận hàng.",
)


def sale_text(*extra_header: str) -> str:
    """A complete sale contract, with extra header lines placed before the parties."""
    lines = [*SALE_HEADER, *extra_header, *SALE_PARTIES, *SALE_BODY]
    return "\n".join(lines)


def doc(*pages: str, source: RecordSource = RecordSource.TEXT) -> DocumentText:
    """A document of the given page texts, numbered from 1."""
    return DocumentText(
        source=source,
        pages=tuple(PageText(number=i, text=text) for i, text in enumerate(pages, start=1)),
    )


def read_fields(*pages: str, source: RecordSource = RecordSource.TEXT) -> tuple[ReadField, ...]:
    """The fields the contract reader reads from the pages (no claim check)."""
    return ContractReader().read(doc(*pages, source=source))


def by_name(fields: tuple[ReadField, ...], name: str, index: int = 0) -> ReadField | None:
    """The field called ``name`` with ``index``, or None when the reader gave none."""
    for item in fields:
        if item.name == name and item.index == index:
            return item
    return None


def party_names(fields: tuple[ReadField, ...]) -> dict[int, str]:
    """Party index to party name, for the fields that are party names."""
    return {item.index: str(item.value) for item in fields if item.name == PARTY_NAME}


def party_roles(fields: tuple[ReadField, ...]) -> dict[int, str]:
    """Party index to party role, for the fields that are party roles."""
    return {item.index: str(item.value) for item in fields if item.name == PARTY_ROLE}


def party_tax_codes(fields: tuple[ReadField, ...]) -> dict[int, str]:
    """Party index to party tax code, for the fields that are tax codes."""
    return {item.index: str(item.value) for item in fields if item.name == PARTY_TAX_CODE}
