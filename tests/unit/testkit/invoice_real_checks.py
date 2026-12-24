"""Content checks of the realistic tuning invoices (M15-T32, fix round 1), read from a drawn draft.

``required_problems``: every invoice shows the contents the law asks for (the title, form, serial,
number, date, both parties with their tax codes and addresses, a label for the buyer, the totals,
the amount in words with its label, and the signature block); a buyer without a tax code is
the only allowance. ``label_problems``: a value written as a
field stands after its label on the same line or under it; the seller's name may stand alone only
as a letterhead at the top of the page.
"""

from __future__ import annotations

from typing import Final

from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    SUBTOTAL,
    TOTAL,
    VAT_TOTAL,
)
from docsearch_testkit.invoice_content import InvoiceDraft
from docsearch_testkit.invoice_page import PageDraft, PlacedText
from docsearch_testkit.invoice_wordings import SIGN_BUYER, SIGN_HINT, SIGN_SELLER
from tests.unit.testkit.invoice_feature_base import placed_texts

REQUIRED: Final = (
    INVOICE_FORM,
    INVOICE_SERIAL,
    INVOICE_NUMBER,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
    BUYER_NAME,
    SUBTOTAL,
    TOTAL,
    AMOUNT_IN_WORDS,
)
TITLE_START: Final = "HÓA ĐƠN"
WORDS_LABELS: Final = (
    "Số tiền viết bằng chữ:",
    "Số tiền bằng chữ",
    "Bằng chữ:",
    "Tổng tiền bằng chữ",
)
BUYER_LABELS: Final = ("mua hàng", "Tên đơn vị")
LETTERHEAD_BASELINE: Final = 150.0
TOLERANCE: Final = 0.5
ABOVE_REACH: Final = 20.0
LINE_CLEARANCE: Final = 2.0
BACKSLASH: Final = "\\"


def _names(draft: InvoiceDraft) -> set[str]:
    return {item.name for item in draft.fields()}


def _texts(draft: InvoiceDraft) -> list[str]:
    return [placed.text for _, placed in placed_texts(draft)]


def required_problems(draft: InvoiceDraft, tags: frozenset[str]) -> list[str]:
    """What the invoice lacks of the contents the law asks for; empty when it has them all."""
    names = _names(draft)
    texts = _texts(draft)
    problems = [f"no field {name}" for name in REQUIRED if name not in names]
    if not any(text.startswith(TITLE_START) for text in texts):
        problems.append("no title")
    if "buyer_no_tax_code" not in tags and BUYER_TAX_CODE not in names:
        problems.append("no buyer tax code")
    if BACKSLASH not in texts and VAT_TOTAL not in names:
        problems.append("no VAT line")
    if sum(text.startswith("Địa chỉ") for text in texts) < 2:
        problems.append("fewer than two addresses")
    if not any(label in text for text in texts for label in BUYER_LABELS):
        problems.append("no buyer label")
    if not any(text.startswith(WORDS_LABELS) for text in texts):
        problems.append("no label of the amount in words")
    if not all(item in texts for item in (SIGN_BUYER, SIGN_SELLER, SIGN_HINT)):
        problems.append("no signature block")
    return problems


def _label_left(value: PlacedText, label: PlacedText) -> bool:
    return abs(label.baseline - value.baseline) < TOLERANCE and label.right <= value.x + TOLERANCE


def _label_above(value: PlacedText, label: PlacedText) -> bool:
    gap = value.baseline - label.baseline
    return 0 < gap <= ABOVE_REACH and label.x < value.right and value.x < label.right


def _labelled(value: PlacedText, page: PageDraft) -> bool:
    return any(
        (_label_left(value, other) or _label_above(value, other))
        for other in page.texts
        if other is not value and not other.fields
    )


def label_problems(draft: InvoiceDraft) -> list[str]:
    """Each field written as a passage stands after its label or under it. The seller's name needs
    none only as a letterhead above the line of the page middle."""
    problems: list[str] = []
    for number, page in enumerate(draft.pages, start=1):
        for placed in page.texts:
            for piece in placed.fields:
                if not placed.text.startswith(piece.raw):
                    continue
                if piece.name == SELLER_NAME and placed.baseline < LETTERHEAD_BASELINE:
                    continue
                if not _labelled(placed, page):
                    problems.append(f"page {number}: {piece.name} stands with no label before it")
    return problems


def line_problems(draft: InvoiceDraft) -> list[str]:
    """Each text that a vertical table line crosses or nearly touches: on a scan the line and the
    digits would run together. The texts themselves are not repeated in the message."""
    problems: list[str] = []
    for number, page in enumerate(draft.pages, start=1):
        for rule in page.rules:
            if rule.boxed or rule.x0 != rule.x1:
                continue
            problems.extend(
                f"page {number}: a line at x={rule.x0:.1f} touches a text"
                for placed in page.texts
                if rule.y0 < placed.baseline < rule.y1
                and placed.x - LINE_CLEARANCE < rule.x0 < placed.right + LINE_CLEARANCE
            )
    return problems
