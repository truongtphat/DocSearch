"""Wordings of the tuning invoice families (M15-T19): the labels printed in front of each value.

A ``Words`` set is one way of printing an invoice's labels. Five distinct sets (apart from
bilingual and slash variants of the same words) are used by the tuning families: the common
Vietnamese set, the "người bán / người mua" set with a person line for the buyer, the "bên bán
/ bên mua" set, a set whose seller has no heading line, and the letterhead set. Labels that
are empty mean that the label is not printed. Held-out and gate families have their own words.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Final


@dataclass(frozen=True, slots=True)
class Words:
    """The printed labels of one wording set (see the module docstring)."""

    title: str
    title2: str
    form: str
    serial: str
    number: str
    date_label: str
    currency: str
    seller: str
    seller_name: str
    buyer: str
    buyer_name: str
    buyer_person: str
    tax: str
    buyer_tax: str
    address: str
    subtotal: str
    vat: str
    total: str
    words: str
    lookup: str
    phone: str
    bank: str


HEAD: Final[tuple[str, ...]] = (
    "STT",
    "Tên hàng hóa, dịch vụ",
    "ĐVT",
    "Số lượng",
    "Đơn giá",
    "Thành tiền",
)
PAYMENT: Final = "Hình thức thanh toán:"
SIGNED_BY: Final = "Được ký bởi:"
SIGNED_ON: Final = "Ngày ký:"
SIGN_BUYER: Final = "Người mua hàng"
SIGN_SELLER: Final = "Người bán hàng"
SIGN_HINT: Final = "(Ký, ghi rõ họ tên)"
PROVIDER: Final = "Đơn vị cung cấp giải pháp hóa đơn điện tử:"
COLUMN_NUMBERS: Final = "1 2 3 4 5 6 = 4 x 5"

VI: Final = Words(
    title="HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
    title2="",
    form="Mẫu số:",
    serial="Ký hiệu:",
    number="Số:",
    date_label="",
    currency="Đơn vị tiền tệ:",
    seller="Đơn vị bán hàng:",
    seller_name="Tên đơn vị:",
    buyer="Đơn vị mua hàng:",
    buyer_name="Tên đơn vị:",
    buyer_person="",
    tax="Mã số thuế:",
    buyer_tax="Mã số thuế:",
    address="Địa chỉ:",
    subtotal="Cộng tiền hàng:",
    vat="Tiền thuế GTGT:",
    total="Tổng cộng thanh toán:",
    words="Số tiền bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
BILINGUAL: Final = replace(
    VI,
    form="Mẫu số (Form):",
    serial="Ký hiệu (Serial):",
    number="Số (No.):",
    currency="Đơn vị tiền tệ (Currency):",
    seller="Đơn vị bán hàng (Seller):",
    seller_name="Tên đơn vị (Name):",
    buyer="Đơn vị mua hàng (Buyer):",
    buyer_name="Tên đơn vị (Name):",
    tax="Mã số thuế (Tax code):",
    buyer_tax="Mã số thuế (Tax code):",
    address="Địa chỉ (Address):",
    subtotal="Cộng tiền hàng (Subtotal):",
    vat="Tiền thuế GTGT (VAT):",
    total="Tổng cộng (Total):",
    words="Số tiền bằng chữ (In words):",
)
SLASH: Final = replace(
    VI,
    tax="Mã số thuế / Tax code:",
    buyer_tax="Mã số thuế / Tax code:",
)
PEOPLE: Final = Words(
    title="HÓA ĐƠN BÁN HÀNG",
    title2="",
    form="Mẫu số:",
    serial="Ký hiệu HĐ:",
    number="Số HĐ:",
    date_label="Ngày hóa đơn:",
    currency="Loại tiền:",
    seller="Người bán:",
    seller_name="Tên người bán:",
    buyer="Người mua:",
    buyer_name="Tên đơn vị:",
    buyer_person="Họ tên người mua hàng:",
    tax="MST:",
    buyer_tax="MST:",
    address="Địa chỉ:",
    subtotal="Tổng tiền hàng:",
    vat="Tổng tiền thuế GTGT:",
    total="Tổng tiền thanh toán:",
    words="Bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
BIDS: Final = Words(
    title="HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
    title2="",
    form="Mẫu số:",
    serial="Ký hiệu hóa đơn:",
    number="Số hóa đơn:",
    date_label="",
    currency="Đơn vị tiền tệ:",
    seller="Bên bán hàng:",
    seller_name="Tên đơn vị bán:",
    buyer="Bên mua hàng:",
    buyer_name="Tên đơn vị:",
    buyer_person="",
    tax="Mã số thuế:",
    buyer_tax="Mã số thuế người mua:",
    address="Địa chỉ:",
    subtotal="Cộng tiền hàng hóa, dịch vụ:",
    vat="Thuế GTGT (10%):",
    total="Tổng cộng:",
    words="Số tiền viết bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
NO_HEADING: Final = Words(
    title="HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
    title2="",
    form="Mẫu số:",
    serial="Ký hiệu:",
    number="Số hóa đơn (Invoice No.):",
    date_label="",
    currency="Đơn vị tiền tệ:",
    seller="Người bán:",
    seller_name="",
    buyer="Đơn vị mua hàng:",
    buyer_name="Tên đơn vị:",
    buyer_person="",
    tax="Mã số thuế:",
    buyer_tax="Mã số thuế:",
    address="Địa chỉ:",
    subtotal="Tổng tiền chưa thuế:",
    vat="Tiền thuế GTGT:",
    total="Tổng cộng tiền thanh toán:",
    words="Số tiền bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
LETTERHEAD: Final = Words(
    title="HÓA ĐƠN",
    title2="VAT INVOICE",
    form="Mẫu số:",
    serial="Ký hiệu:",
    number="Hóa đơn số:",
    date_label="",
    currency="Loại tiền tệ:",
    seller="",
    seller_name="",
    buyer="Đơn vị mua hàng:",
    buyer_name="Tên đơn vị:",
    buyer_person="Họ tên người mua:",
    tax="Mã số thuế:",
    buyer_tax="Mã số thuế:",
    address="Địa chỉ:",
    subtotal="Cộng hàng hóa:",
    vat="Tiền thuế:",
    total="Tổng số thanh toán:",
    words="Bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
