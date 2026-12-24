"""More tuning invoice families (M15-T13, fix round 3): four looks with wordings the first eight
tuning families do not use.

They are tuning families like those of ``invoice_layouts`` (the rules may be written against
them) and are added to the tuning set by ``invoice_gen``. Their wordings come from the label
grammar of the reader (``fields/invoices/label_grammar``) and from general knowledge of
Vietnamese and English invoices: each label group has at least three forms here that no older
tuning family prints. One family has a title split over two lines, one an English table heading,
one an address line with no label under the name. Existing families, seeds and files are not
changed. Never read by a rule of a held-out or gate family.
"""

from __future__ import annotations

import random
from typing import Final

from docsearch.domain.document_fields import DocumentType
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_content import InvoiceFamily, Spec, Style
from docsearch_testkit.invoice_layouts import _draw
from docsearch_testkit.invoice_look import Look
from docsearch_testkit.invoice_page import PageDraft
from docsearch_testkit.invoice_wordings import Words

# Two-line title: "HÓA ĐƠN" over "GIÁ TRỊ GIA TĂNG"; the others have one-line titles.
SPLIT_TITLE: Final[Words] = Words(
    title="HÓA ĐƠN",
    title2="GIÁ TRỊ GIA TĂNG",
    form="Mẫu hóa đơn:",
    serial="Seri:",
    number="Số HĐĐT:",
    date_label="Ngày lập:",
    currency="Đơn vị tính tiền:",
    seller="Bên bán:",
    seller_name="Tên công ty:",
    buyer="Đơn vị mua:",
    buyer_name="Tên khách hàng:",
    buyer_person="",
    tax="Mã số DN:",
    buyer_tax="Mã số thuế bên mua:",
    address="Địa chỉ:",
    subtotal="Thành tiền trước thuế:",
    vat="Tổng thuế:",
    total="Số tiền phải thanh toán:",
    words="Viết bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
ENGLISH_TABLE: Final[Words] = Words(
    title="HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
    title2="",
    form="Form No:",
    serial="Series:",
    number="Invoice number:",
    date_label="Invoice date:",
    currency="Currency:",
    seller="Seller:",
    seller_name="Company name:",
    buyer="Buyer:",
    buyer_name="Company:",
    buyer_person="",
    tax="Tax code:",
    buyer_tax="Tax ID:",
    address="Address:",
    subtotal="Subtotal:",
    vat="VAT amount:",
    total="Total amount:",
    words="Amount in words:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
ENGLISH_HEAD: Final[tuple[str, ...]] = (
    "No.",
    "Description",
    "Unit",
    "Qty",
    "Unit price",
    "Amount",
)
ELECTRONIC_TITLE: Final[Words] = Words(
    title="HÓA ĐƠN ĐIỆN TỬ",
    title2="",
    form="Mẫu số hóa đơn:",
    serial="Số ký hiệu:",
    number="Số chứng từ hóa đơn:",
    date_label="Ngày phát hành:",
    currency="Đồng tiền thanh toán:",
    seller="Nhà cung cấp:",
    seller_name="Tên tổ chức:",
    buyer="Khách hàng:",
    buyer_name="Tên khách hàng:",
    buyer_person="",
    tax="Mã thuế:",
    buyer_tax="MST người mua:",
    address="Địa chỉ:",
    subtotal="Cộng tiền hàng chưa thuế:",
    vat="Tổng số tiền thuế:",
    total="Tổng số tiền thanh toán:",
    words="Tổng số tiền bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)
# No address label: the address line stands under the name as plain text.
PLAIN_ADDRESS: Final[Words] = Words(
    title="HÓA ĐƠN GIÁ TRỊ GIA TĂNG",
    title2="",
    form="Ký hiệu mẫu số:",
    serial="Serial No:",
    number="No:",
    date_label="Ngày tháng năm:",
    currency="Đơn vị tính tiền:",
    seller="Tổ chức bán hàng:",
    seller_name="Tên đơn vị bán hàng:",
    buyer="Tổ chức mua hàng:",
    buyer_name="Tên đơn vị mua hàng:",
    buyer_person="",
    tax="Mã số doanh nghiệp:",
    buyer_tax="Mã số thuế bên mua:",
    address="",
    subtotal="Tổng tiền hàng hóa dịch vụ:",
    vat="Thuế VAT:",
    total="Tổng giá trị thanh toán:",
    words="Viết bằng chữ:",
    lookup="Mã tra cứu:",
    phone="Điện thoại:",
    bank="Số tài khoản:",
)

MORE_LOOKS: Final[dict[str, Look]] = {
    "inv_split_title": Look(
        words=SPLIT_TITLE,
        parties="above",
        boxed=True,
        ids="line",
        date="slash",
        marker="VNĐ",
        currency_line=False,
        tax_spaced=True,
        distractors=("lookup",),
        numbers_right=True,
        signature=True,
        payment=True,
    ),
    "inv_english_table": Look(
        words=ENGLISH_TABLE,
        parties="beside",
        label_left=False,
        ids="stacked",
        joined_serial=True,
        date="slash",
        totals="block",
        style=Style.COMMA,
        marker="VND",
        head=ENGLISH_HEAD,
    ),
    "inv_electronic": Look(
        words=ELECTRONIC_TITLE,
        parties="above",
        label_left=True,
        ids="stacked",
        date="slash",
        totals="block",
        style=Style.COMMA,
        marker="VND",
        currency_line=False,
        numbers_right=True,
        distractors=("phone",),
        signature=True,
    ),
    "inv_plain_address": Look(
        words=PLAIN_ADDRESS,
        parties="above",
        boxed=True,
        ids="line",
        zeros=True,
        date="slash",
        totals="block",
        marker="đ",
        currency_line=False,
        signature=True,
        signed=True,
    ),
}

MORE_SPECS: Final[dict[str, Spec]] = {
    "inv_split_title": Spec(rows=4, rates=("10%", "8%")),
    "inv_english_table": Spec(rows=3),
    "inv_electronic": Spec(rows=5, rates=("10%",), discount=True),
    "inv_plain_address": Spec(rows=4, rates=("8%",)),
}

MORE_TAGS: Final[dict[str, str]] = {
    "inv_split_title": (
        "seller_above label_left boxes ids_line zeros date_slash totals_rows amount_dot "
        "marker_vnde no_currency_line tax_spaced numbers_right signature payment_method "
        "distract_lookup"
    ),
    "inv_english_table": (
        "seller_beside label_above no_box ids_stacked joined_serial zeros date_slash "
        "totals_block amount_comma marker_vnd"
    ),
    "inv_electronic": (
        "seller_above label_left no_box ids_stacked zeros date_slash totals_block "
        "amount_comma marker_vnd no_currency_line numbers_right distract_phone signature"
    ),
    "inv_plain_address": (
        "seller_above label_left boxes ids_line zeros date_slash totals_block amount_dot "
        "marker_dong no_currency_line signature signing_date"
    ),
}


def _family(name: str) -> InvoiceFamily:
    look = MORE_LOOKS[name]
    spec = MORE_SPECS[name]

    def layout(rng: random.Random) -> tuple[PageDraft, ...]:
        return _draw(look, spec, rng)

    return InvoiceFamily(
        name=name,
        split=Split.TUNING,
        doc_type=DocumentType.INVOICE,
        tags=frozenset(MORE_TAGS[name].split()),
        layout=layout,
    )


MORE_INVOICES: Final[tuple[InvoiceFamily, ...]] = tuple(_family(name) for name in MORE_LOOKS)
