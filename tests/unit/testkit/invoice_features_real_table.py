"""Feature checks of the realistic tuning invoices (M15-T32): table, totals, amounts and pages.

The companion of ``invoice_features_real``: one predicate per tag, read from the drawn draft. The
amount checks read the written passage of the total (its number and its marker), the page checks
read the page of each passage.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch_testkit.field_truth import TOTAL
from docsearch_testkit.invoice_content import InvoiceDraft
from docsearch_testkit.invoice_page import FieldPiece, PlacedText
from tests.unit.testkit.invoice_feature_base import Check, fields_named, placed_texts

LINE: Final = 14.0
TOLERANCE: Final = 0.5
ENGLISH_HEADS: Final = ("(Unit price)", "(Amount)", "(Description)", "(Goods and services)")
ITEM_SECOND_NAMES: Final = frozenset(
    {"phiên bản thử nghiệm", "gói cài đặt mẫu", "bản quyền sử dụng năm 2026"}
)
RATE_TEXTS: Final = frozenset({"10%", "8%", "5%", "KCT"})
NO_VAT_TEXTS: Final = frozenset({"0", "\\"})
SPACED_AMOUNT: Final = re.compile(r"\d{1,3}( \d{3})+")
COMMA_AMOUNT: Final = re.compile(r"\d{1,3}(,\d{3})+")
THREE_HEADINGS: Final = ("Tiền hàng", "Tiền thuế GTGT", "Thanh toán")


def _placed(draft: InvoiceDraft) -> list[PlacedText]:
    return [placed for _, placed in placed_texts(draft)]


def _exact(draft: InvoiceDraft, text: str) -> list[PlacedText]:
    return [placed for placed in _placed(draft) if placed.text == text]


def _prefixed(draft: InvoiceDraft, prefix: str) -> list[PlacedText]:
    return [placed for placed in _placed(draft) if placed.text.startswith(prefix)]


def _total(draft: InvoiceDraft) -> tuple[PlacedText, FieldPiece] | None:
    """The written total and its field piece (the number is the passage)."""
    found = fields_named(draft, TOTAL)
    if not found:
        return None
    _, placed, piece = found[0]
    return placed, piece


def table_head_two_lines(draft: InvoiceDraft) -> bool:
    """A heading in two lines: "Đơn giá" and "(VND)" under it, both ending at the same edge."""
    return any(
        abs(below.baseline - top.baseline - LINE) < TOLERANCE
        and abs(below.right - top.right) < TOLERANCE
        for top in _exact(draft, "Đơn giá")
        for below in _exact(draft, "(VND)")
    )


def table_head_english(draft: InvoiceDraft) -> bool:
    """The English words of the table heading, in brackets."""
    return any(_exact(draft, text) for text in ENGLISH_HEADS)


def column_index_row(draft: InvoiceDraft) -> bool:
    """A row of column numbers under the heading: (1), (2), ..."""
    return bool(_exact(draft, "(1)")) and bool(_exact(draft, "(2)"))


def spaced_thousands(draft: InvoiceDraft) -> bool:
    """Amounts with a space between the groups of three digits: "8 856 000"."""
    total = _total(draft)
    return total is not None and bool(SPACED_AMOUNT.fullmatch(total[1].raw))


def no_marker(draft: InvoiceDraft) -> bool:
    """The total written without any marker: the passage is the whole text."""
    total = _total(draft)
    return total is not None and total[0].text == total[1].raw


def marker_d(draft: InvoiceDraft) -> bool:
    """The total with the one-letter marker "đ" after it."""
    total = _total(draft)
    return total is not None and total[0].text.endswith(" đ")


def marker_dong_word(draft: InvoiceDraft) -> bool:
    """The total with the word "đồng" after it."""
    total = _total(draft)
    return total is not None and total[0].text.endswith(" đồng")


def marker_vnd_code(draft: InvoiceDraft) -> bool:
    """The total with the currency code "VND" after it."""
    total = _total(draft)
    return total is not None and total[0].text.endswith(" VND")


def comma_thousands(draft: InvoiceDraft) -> bool:
    """The total with commas between the groups of three digits: "8,856,000"."""
    total = _total(draft)
    return total is not None and bool(COMMA_AMOUNT.fullmatch(total[1].raw))


def item_name_two_lines(draft: InvoiceDraft) -> bool:
    """An item name that runs on to a second line under it."""
    return any(placed.text in ITEM_SECOND_NAMES for placed in _placed(draft))


def discount_row(draft: InvoiceDraft) -> bool:
    """A discount line in the item table."""
    return bool(_exact(draft, "Chiết khấu thương mại"))


def note_row(draft: InvoiceDraft) -> bool:
    """A free text note under the table: "Ghi chú: ..."."""
    return bool(_prefixed(draft, "Ghi chú:"))


def rate_in_rows(draft: InvoiceDraft) -> bool:
    """A VAT rate written in a row of the table: "10%" or "KCT"."""
    return any(placed.text in RATE_TEXTS for placed in _placed(draft))


def zero_or_dash_vat(draft: InvoiceDraft) -> bool:
    """No VAT on an exempt invoice: "0", or a backslash where the VAT stands."""
    return any(placed.text in NO_VAT_TEXTS for placed in _placed(draft))


def totals_long_labels(draft: InvoiceDraft) -> bool:
    """The long total labels: "Tiền thuế GTGT (10%)" and "Tổng cộng tiền thanh toán"."""
    return bool(_prefixed(draft, "Tiền thuế GTGT (")) and bool(
        _prefixed(draft, "Tổng cộng tiền thanh toán")
    )


def totals_by_rate(draft: InvoiceDraft) -> bool:
    """A summary by VAT rate: a caption, a heading "Thuế suất" and a last row "Cộng"."""
    return all(_exact(draft, text) for text in ("Tổng hợp", "Thuế suất", "Cộng"))


def three_numbers_row(draft: InvoiceDraft) -> bool:
    """Three numbers of one row, each under its heading; the total is the last of them."""
    headings = [_exact(draft, text) for text in THREE_HEADINGS]
    total = _total(draft)
    if total is None or not all(headings):
        return False
    return total[0].baseline > headings[2][0].baseline


def totals_page_two(draft: InvoiceDraft) -> bool:
    """The item table over two pages, the total on page two and not on page one."""
    pages = {number for number, _, _ in fields_named(draft, TOTAL)}
    return len(draft.pages) == 2 and pages == {2}


def heading_repeated(draft: InvoiceDraft) -> bool:
    """The table heading repeated at the top of the second page."""
    pages = {number for number, placed in placed_texts(draft) if placed.text == "Thành tiền"}
    return len(draft.pages) == 2 and pages == {1, 2}


def _table_checks() -> dict[str, Check]:
    return {
        "table_head_two_lines": table_head_two_lines,
        "table_head_english": table_head_english,
        "column_index_row": column_index_row,
        "spaced_thousands": spaced_thousands,
        "no_marker": no_marker,
        "marker_d": marker_d,
        "marker_dong_word": marker_dong_word,
        "marker_vnd_code": marker_vnd_code,
        "comma_thousands": comma_thousands,
        "item_name_two_lines": item_name_two_lines,
        "discount_row": discount_row,
        "note_row": note_row,
        "rate_in_rows": rate_in_rows,
        "zero_or_dash_vat": zero_or_dash_vat,
        "totals_long_labels": totals_long_labels,
        "totals_by_rate": totals_by_rate,
        "three_numbers_row": three_numbers_row,
        "totals_page_two": totals_page_two,
        "heading_repeated": heading_repeated,
    }


TABLE_CHECKS: Final[dict[str, Check]] = _table_checks()
