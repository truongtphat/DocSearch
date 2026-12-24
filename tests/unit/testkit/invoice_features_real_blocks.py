"""Feature checks of the realistic tuning invoices (M15-T32, fix round 1): blocks and page look.

Read from the drawn draft: the lookup line, a valid signature, the amount in words under its
label, the table lines and the frame of the page, and the rate summary with a total column.
``CHECKS`` in ``invoice_features`` merges these with the other real-family checks.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch_testkit.field_truth import AMOUNT_IN_WORDS, TOTAL
from docsearch_testkit.invoice_content import InvoiceDraft
from docsearch_testkit.invoice_page import Rule
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT
from tests.unit.testkit.invoice_feature_base import Check, fields_named, placed_texts
from tests.unit.testkit.invoice_features_real import (
    TOLERANCE,
    _below,
    _exact,
    _placed,
    _same_line,
)

FRAME_LEFT: Final = float(MARGIN)
FRAME_RIGHT: Final = float(PAGE_RECT.width - MARGIN)
SIGNED_DAY: Final = re.compile(r"Ký ngày: \d{2}/\d{2}/\d{4}")
RATE_TOTAL_HEADINGS: Final = ("Tiền trước thuế", "Thành tiền trước thuế GTGT")


def _rules(draft: InvoiceDraft) -> list[Rule]:
    return [rule for page in draft.pages for rule in page.rules]


def lookup_line(draft: InvoiceDraft) -> bool:
    """A line that says where to look the invoice up, with a lookup code: "Mã tra cứu:"."""
    return any(
        placed.text.startswith("Tra cứu tại:") and "Mã tra cứu:" in placed.text
        for _, placed in placed_texts(draft)
    )


def signature_valid(draft: InvoiceDraft) -> bool:
    """A valid signature: "Signature Valid", the signer's name and a signing day in dd/mm/yyyy."""
    texts = [placed.text for _, placed in placed_texts(draft)]
    return (
        "Signature Valid" in texts
        and any(text.startswith("Ký bởi: ") for text in texts)
        and any(SIGNED_DAY.fullmatch(text) is not None for text in texts)
    )


def words_below(draft: InvoiceDraft) -> bool:
    """The amount in words on the line under its label, starting at the label's left edge."""
    found = fields_named(draft, AMOUNT_IN_WORDS)
    if not found:
        return False
    _, words, _ = found[0]
    return any(_below(label, words) for label in _placed(draft) if not label.fields)


def grid_full(draft: InvoiceDraft) -> bool:
    """The item table with a line on every column edge (vertical lines inside the table)."""
    return any(not rule.boxed and rule.x0 == rule.x1 for rule in _rules(draft))


def grid_horizontal(draft: InvoiceDraft) -> bool:
    """The item table with horizontal lines only: lines across, none down the columns."""
    horizontal = [rule for rule in _rules(draft) if not rule.boxed and rule.y0 == rule.y1]
    vertical = [rule for rule in _rules(draft) if not rule.boxed and rule.x0 == rule.x1]
    return bool(horizontal) and not vertical


def frame_page(draft: InvoiceDraft) -> bool:
    """A frame round the whole page, on the margins."""
    return any(
        rule.boxed
        and abs(rule.x0 - FRAME_LEFT) < TOLERANCE
        and abs(rule.x1 - FRAME_RIGHT) < TOLERANCE
        for rule in _rules(draft)
    )


def rate_total_column(draft: InvoiceDraft) -> bool:
    """The summary by rate with a total column: its last row "Cộng" carries the payment total
    under the heading "Tổng tiền"."""
    headings = [text for text in RATE_TOTAL_HEADINGS if _exact(draft, text)]
    if not headings or not _exact(draft, "Tổng tiền"):
        return False
    sums = _exact(draft, "Cộng")
    return any(
        _same_line(line, piece) and piece.fields and piece.fields[0].name == TOTAL
        for line in sums
        for piece in _placed(draft)
    )


def _block_checks() -> dict[str, Check]:
    return {
        "lookup_line": lookup_line,
        "signature_valid": signature_valid,
        "words_below": words_below,
        "grid_full": grid_full,
        "grid_horizontal": grid_horizontal,
        "frame_page": frame_page,
        "rate_total_column": rate_total_column,
    }


BLOCK_CHECKS: Final[dict[str, Check]] = _block_checks()
