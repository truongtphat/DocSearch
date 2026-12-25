"""Label lists of the invoice reader (M15-T13): every word the rules look for, in one place.

The forms of a label are built from parts in ``label_grammar`` (with and without " / English"
and "(English)"); this module names the lists each field uses and adds the blockers and the
words of the rules. Words are written as on papers, with accents; matching folds them (see
``fields.matching``). Labels are written without commas, colons or stops inside (a label with one
never matches), so "No." is written "No": the stop after it is still allowed by the finder.
A *blocker* is a longer label that stands for another field, so a short label inside it does not
match (``Số`` inside ``Số tài khoản``). Lists are tuples: no global mutable state. Pure data.
"""

from __future__ import annotations

from typing import Final

from docsearch.fields.invoices import label_amounts as amounts
from docsearch.fields.invoices import label_grammar as grammar

# The groups whose forms are searched anywhere in a cell. A form written in plain ASCII ("Name",
# "Total", "Tax") is a short English word: matched inside a Vietnamese word it would cut it ("năm"
# reads as "Name" with one letter changed), so it counts only where it begins its cell.
_GROUPS: Final[tuple[tuple[str, ...], ...]] = (
    grammar.FORM_GRAMMAR,
    grammar.SERIAL_GRAMMAR,
    grammar.NUMBER_GRAMMAR,
    grammar.DATE_GRAMMAR,
    grammar.SELLER_GRAMMAR,
    grammar.BUYER_GRAMMAR,
    grammar.NAME_GRAMMAR,
    grammar.TAX_GRAMMAR,
    amounts.SUBTOTAL_GRAMMAR,
    amounts.VAT_GRAMMAR,
    amounts.TOTAL_GRAMMAR,
    amounts.WORDS_GRAMMAR,
    amounts.CURRENCY_GRAMMAR,
)
ANYWHERE_LABELS: Final[tuple[str, ...]] = tuple(
    dict.fromkeys(item for group in _GROUPS for item in group if not item.isascii())
)
ASCII_LABELS: Final[tuple[str, ...]] = tuple(
    dict.fromkeys(item for group in _GROUPS for item in group if item.isascii())
)

# Heading of the invoice: the form, the serial and the number, printed above the item table.
FORM_LABELS: Final[tuple[str, ...]] = grammar.FORM_GRAMMAR
SERIAL_LABELS: Final[tuple[str, ...]] = grammar.SERIAL_GRAMMAR
# English forms of the serial and the number: searched only where they begin a cell (a bracket
# "(Serial No.)" must not cut the value of the Vietnamese label before it).
ENGLISH_SERIAL_LABELS: Final[tuple[str, ...]] = grammar.SERIAL_ENGLISH
# "No" and "Invoice No" stand inside brackets too ("Số (No.)"): a label counts only where it begins
# its cell (``PageLayout.occurrences``), so a bracket never gives the number.
NUMBER_LABELS: Final[tuple[str, ...]] = grammar.NUMBER_GRAMMAR
ENGLISH_NUMBER_LABELS: Final[tuple[str, ...]] = grammar.NUMBER_ENGLISH
NUMBER_BLOCKERS: Final[tuple[str, ...]] = grammar.NUMBER_BLOCKER_PHRASES
# The issue date: the date labels, then the date that begins its cell.
DATE_LABELS: Final[tuple[str, ...]] = grammar.DATE_GRAMMAR
# A cell that names another date is never the issue date. These are phrases, so the single word
# "ký" of "Ký hiệu" does not count.
NOT_DATE_PHRASES: Final[tuple[str, ...]] = (
    "ngày ký",
    "ký ngày",
    "ký bởi",
    "signed",
    "signing",
    "ngày giao",
    "giao hàng",
    "delivery",
    "hạn thanh toán",
    "ngày hết hạn",
    "ngày đến hạn",
    "due date",
)
# Another paper or event a date may name ("Theo hợp đồng số … ngày …"): its date is no issue date.
OTHER_PAPER_WORDS: Final[tuple[str, ...]] = (
    "hợp đồng",
    "đơn hàng",
    "đơn đặt hàng",
    "phiếu",
    "thay thế",
    "điều chỉnh",
    "căn cứ",
    "theo",
    "quyết định",
    "contract",
    "order",
)

# The title of another paper (not an invoice): on its own line above an invoice's title, or before
# the invoice title on the same line ("BIÊN BẢN HỦY HÓA ĐƠN", "CÔNG TY … BẢNG KÊ HÓA ĐƠN").
PAPER_TITLES: Final[tuple[str, ...]] = (
    "biên bản",
    "biên lai",
    "bảng kê",
    "đề nghị",
    "phiếu",
    "giấy",
    "báo giá",
    "công văn",
    "thông báo",
    "hợp đồng",
    "phụ lục",
    "đơn đặt hàng",
    "đơn hàng",
    "quyết định",
    "tờ khai",
    "proforma",
    "quotation",
    "receipt",
    "delivery note",
    "contract",
    "minutes",
)
# The total of a sales invoice ("HÓA ĐƠN BÁN HÀNG"): one line, with a comma the label finder cannot
# match, so it is read by ``amounts.sales_readings``.
SALES_TOTAL_LABEL: Final[str] = "Cộng tiền bán hàng hóa, dịch vụ"


def _without(items: tuple[str, ...], blockers: tuple[str, ...]) -> tuple[str, ...]:
    """The labels that do not stand for a blocker: the blocker itself, or with its English part
    ("Người bán hàng (Seller)") or a stop after it."""

    def blocked(item: str) -> bool:
        return any(
            item == blocker or (item.startswith(blocker) and item[len(blocker)] in " (/")
            for blocker in blockers
        )

    return tuple(item for item in items if not blocked(item))


# Parties. The seller's and the buyer's heading, and the name and tax-code labels inside a block.
# A blocker is a signature-block heading: it is never a party heading.
# A signature heading ("Người bán hàng" over "(Ký, ghi rõ họ tên)") is no blocker: it is left out of
# the headings by its hint (``party_columns``), so the same heading beside a name still counts.
SELLER_BLOCKERS: Final[tuple[str, ...]] = ("Thông tin người bán hàng",)
SELLER_LABELS: Final[tuple[str, ...]] = _without(grammar.SELLER_GRAMMAR, SELLER_BLOCKERS)
BUYER_BLOCKERS: Final[tuple[str, ...]] = ("Khách hàng phải trả",)
BUYER_LABELS: Final[tuple[str, ...]] = _without(grammar.BUYER_GRAMMAR, BUYER_BLOCKERS)
ORG_NAME_LABELS: Final[tuple[str, ...]] = grammar.NAME_GRAMMAR
# The role of a name label that has no heading above it: "mua" or "khách hàng" make the buyer.
BUYER_WORDS: Final[tuple[str, ...]] = ("mua", "khách hàng", "customer", "buyer")
# The neutral label that starts the buyer's block when no buyer heading stands (M15-T30).
BUYER_BLOCK_LABELS: Final[tuple[str, ...]] = ("Tên đơn vị",)
SELLER_WORDS: Final[tuple[str, ...]] = ("bán", "seller")
PERSON_LABELS: Final[tuple[str, ...]] = (
    "Họ tên người mua hàng",
    "Họ tên người mua",
    "Họ và tên người mua",
)
TAX_LABELS: Final[tuple[str, ...]] = grammar.TAX_GRAMMAR

# Totals and their words. A per-rate line ("Thuế GTGT (10%)") is never a total: see ``totals``.
SUBTOTAL_LABELS: Final[tuple[str, ...]] = amounts.SUBTOTAL_GRAMMAR
VAT_LABELS: Final[tuple[str, ...]] = amounts.VAT_GRAMMAR
TOTAL_LABELS: Final[tuple[str, ...]] = amounts.TOTAL_GRAMMAR
# A bare "Tổng", "Cộng" or "Total" is a total only when the figures or the words confirm it.
BARE_TOTAL_LABELS: Final[tuple[str, ...]] = amounts.BARE_TOTAL_LABELS
WORDS_LABELS: Final[tuple[str, ...]] = amounts.WORDS_GRAMMAR
CURRENCY_LABELS: Final[tuple[str, ...]] = amounts.CURRENCY_GRAMMAR

# The table heading (a line with one of these starts the item table) and the title.
TABLE_HEADING: Final[tuple[str, ...]] = ("Thành tiền",)
# A line with at least two of these column names is the table heading too.
TABLE_COLUMNS: Final[tuple[str, ...]] = amounts.COLUMN_GRAMMAR
TITLE_KIND: Final[str] = "hóa đơn"
TITLE_KIND_EN: Final[str] = "vat invoice"
TITLE_KIND_ONLY: Final[str] = "invoice"  # a title of its own: "INVOICE"
# Words that may follow the title kind: "GIÁ TRỊ GIA TĂNG", "BÁN HÀNG", "ĐIỆN TỬ", "(VAT)".
TITLE_TAIL: Final[tuple[str, ...]] = (
    "giá",
    "trị",
    "gia",
    "tăng",
    "bán",
    "hàng",
    "điện",
    "tử",
    "gtgt",
    "vat",
    "invoice",
    "thông",
    "thường",
)
# The signs of an invoice besides its title (at least two of five kinds).
SIGN_TOTAL_LABELS: Final[tuple[str, ...]] = (*TOTAL_LABELS, *SUBTOTAL_LABELS)
SIGN_PARTY_LABELS: Final[tuple[str, ...]] = (*SELLER_LABELS, *BUYER_LABELS)

# Company forms: a name line starts with one (Công ty, Chi nhánh …) or ends with one (Co., Ltd).
COMPANY_START: Final[tuple[str, ...]] = (
    "công ty",
    "cty",
    "tnhh",
    "doanh nghiệp",
    "hợp tác xã",
    "chi nhánh",
    "ngân hàng",
    "tổ chức",
    "cơ sở",
)
COMPANY_END: Final[tuple[str, ...]] = ("co ltd", "ltd", "jsc", "corp", "corporation", "company")
# Lines of a letterhead that are never its name: an address, a phone, a web address, an account.
CONTACT_WORDS: Final[tuple[str, ...]] = (
    "địa chỉ",
    "address",
    "điện thoại",
    "tel",
    "fax",
    "website",
    "email",
    "số tài khoản",
)
# A field that may follow a name on its line without a colon ("… Mẫu Một - MST 0101234567"): the
# name ends there. The second list counts only before a figure: "ĐT" and "Tel" are in names too.
NAME_END_LABELS: Final[tuple[str, ...]] = (
    "mã số thuế",
    "địa chỉ",
    "address",
    "điện thoại",
    "số tài khoản",
    "website",
    "email",
)
NAME_END_BEFORE_FIGURE: Final[tuple[str, ...]] = (
    *grammar.TAX_PHRASES,
    *grammar.TAX_ENGLISH,
    "ĐT",
    "SĐT",
    "tel",
    "phone",
    "fax",
    "hotline",
    "STK",
)
# A label that may precede a field's value in a cell of the title line (the sign of an invoice).
TITLE_SIGN_LABELS: Final[tuple[str, ...]] = (
    *FORM_LABELS,
    *SERIAL_LABELS,
    "Số hóa đơn",
    "Số",
    "Mã số thuế",
)

# A title may follow a short part that is no other paper: "VAT HÓA ĐƠN", "E-INVOICE", "LIÊN 1",
# "BẢN THỂ HIỆN CỦA HÓA ĐƠN" (folded words; digits are allowed too).
TITLE_PREFIX_WORDS: Final[tuple[str, ...]] = (
    "vat",
    "tax",
    "sales",
    "e",
    "electronic",
    "commercial",
    "ban",
    "the",
    "hien",
    "cua",
    "lien",
    "trang",
)
# An address line starts with one of these words (or with a number); a province or a city in it
# makes a line an address too. Such a line never continues a name.
ADDRESS_START_WORDS: Final[tuple[str, ...]] = (
    "so",
    "lo",
    "tang",
    "toa",
    "duong",
    "pho",
    "thon",
    "xa",
    "phuong",
    "quan",
    "huyen",
    "kcn",
    "khu",
    "street",
    "ward",
    "district",
    "tp",
    "tinh",
)
PROVINCE_WORDS: Final[tuple[str, ...]] = (
    "ha noi",
    "ho chi minh",
    "da nang",
    "hai phong",
    "can tho",
    "thanh pho",
    "tinh",
)
