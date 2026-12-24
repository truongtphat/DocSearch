"""Party and name checks of the realistic tuning invoices (M15-T32): names, buyers and sellers.

The companion of ``invoice_features_real``: one predicate per tag, read from the drawn draft. A
name that wraps over two lines has the whole name as value and its first line as passage, the rest
right below it (``name_two_lines``). ``invoice_features`` merges these with the other checks.
"""

from __future__ import annotations

from typing import Final

from docsearch_testkit.field_truth import BUYER_NAME, BUYER_TAX_CODE, SELLER_NAME
from docsearch_testkit.invoice_content import InvoiceDraft
from tests.unit.testkit.invoice_feature_base import Check, fields_named, placed_texts
from tests.unit.testkit.invoice_features_real import (
    NAME_MAX,
    NAME_MIN,
    PUNCTUATION,
    _exact,
    _field_texts,
    _prefixed,
    _same_line,
)


def buyer_name_blank(draft: InvoiceDraft) -> bool:
    """A label for the buyer's name with nothing written after it."""
    return bool(_exact(draft, "Họ tên người mua hàng"))


def buyer_no_tax_code(draft: InvoiceDraft) -> bool:
    """A buyer without a tax code: no field of the buyer's tax code on the draft."""
    return not fields_named(draft, BUYER_TAX_CODE) and bool(fields_named(draft, BUYER_NAME))


def name_capitals(draft: InvoiceDraft) -> bool:
    """The seller's name written in capitals."""
    names = fields_named(draft, SELLER_NAME)
    return bool(names) and all(piece.value == str(piece.value).upper() for _, _, piece in names)


def name_long_one_line(draft: InvoiceDraft) -> bool:
    """A company name of 60 to 90 characters on one line, its passage the whole line."""
    for name in (SELLER_NAME, BUYER_NAME):
        for placed in _field_texts(draft, name):
            if NAME_MIN <= len(placed.text) <= NAME_MAX and placed.fields[0].raw == placed.text:
                return True
    return False


def name_punct(draft: InvoiceDraft) -> bool:
    """A buyer's name with commas, dashes, brackets or an ampersand."""
    return any(PUNCTUATION & set(piece.raw) for _, _, piece in fields_named(draft, BUYER_NAME))


def name_two_lines(draft: InvoiceDraft) -> bool:
    """A buyer's name on two lines: its passage is the first line, the rest stands right below."""
    for page, placed, piece in fields_named(draft, BUYER_NAME):
        rest = str(piece.value).removeprefix(piece.raw).strip()
        below = [
            other
            for number, other in placed_texts(draft)
            if number == page and other.x == placed.x and 0 < other.baseline - placed.baseline < 20
        ]
        if rest and [other.text for other in below] == [rest]:
            return True
    return False


def parties_side_by_side(draft: InvoiceDraft) -> bool:
    """The seller and the buyer side by side on one line, the buyer to the right."""
    sellers = _field_texts(draft, SELLER_NAME)
    buyers = _field_texts(draft, BUYER_NAME)
    return any(
        _same_line(seller, buyer) and buyer.x >= seller.x + 150
        for seller in sellers
        for buyer in buyers
    )


def party_extra_lines(draft: InvoiceDraft) -> bool:
    """Phone and bank account lines written around the names."""
    return bool(_prefixed(draft, "Điện thoại:")) and bool(_prefixed(draft, "Số tài khoản:"))


def _party_checks() -> dict[str, Check]:
    return {
        "buyer_name_blank": buyer_name_blank,
        "buyer_no_tax_code": buyer_no_tax_code,
        "name_capitals": name_capitals,
        "name_long_one_line": name_long_one_line,
        "name_punct": name_punct,
        "name_two_lines": name_two_lines,
        "parties_side_by_side": parties_side_by_side,
        "party_extra_lines": party_extra_lines,
    }


PARTY_CHECKS: Final[dict[str, Check]] = _party_checks()
