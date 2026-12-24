"""Feature checks of the figures, the currency, the words and the closing parts (M15-T19).

Each function takes a drawn draft and tells whether the feature is on it. The subtotal's label
is the text on the same line as its value and without a field; its x tells the column.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch_testkit.field_truth import (
    AMOUNT_IN_WORDS,
    BUYER_NAME,
    CURRENCY,
    SELLER_NAME,
    SUBTOTAL,
    TOTAL,
)
from docsearch_testkit.invoice_content import InvoiceDraft
from docsearch_testkit.invoice_parts import DEFAULT_COLUMNS
from docsearch_testkit.invoice_wordings import (
    PAYMENT,
    PROVIDER,
    SIGN_BUYER,
    SIGN_HINT,
    SIGN_SELLER,
    SIGNED_BY,
    SIGNED_ON,
)
from tests.unit.testkit.invoice_feature_base import (
    BESIDE_X,
    any_text,
    first_field,
    issue_day,
    must_raw,
    placed_texts,
    texts_of,
    value_of,
)

SLASH_DATE: Final = re.compile(r"(\d{2})/(\d{2})/(\d{4})")


def _subtotal_label_x(draft: InvoiceDraft) -> float | None:
    """The x of the subtotal's label: the text left of its value on the same line."""
    found = first_field(draft, SUBTOTAL)
    if found is None:
        return None
    page, value = found[0], found[1]
    labels = [
        placed.x
        for number, placed in placed_texts(draft)
        if number == page and not placed.fields and placed.baseline == value.baseline
    ]
    return min(labels) if labels else None


def totals_rows(draft: InvoiceDraft) -> bool:
    return _subtotal_label_x(draft) == DEFAULT_COLUMNS.name


def totals_block(draft: InvoiceDraft) -> bool:
    x = _subtotal_label_x(draft)
    return x is not None and x >= BESIDE_X


def totals_per_rate(draft: InvoiceDraft) -> bool:
    return sum(1 for text in texts_of(draft) if text.startswith("Thuế suất")) >= 2


def rate_on_vat_line(draft: InvoiceDraft) -> bool:
    return any(
        text.startswith("Thuế suất GTGT:") and "Tiền thuế GTGT:" in text for text in texts_of(draft)
    )


def _total(draft: InvoiceDraft) -> str:
    return must_raw(draft, TOTAL)


def amount_dot(draft: InvoiceDraft) -> bool:
    return re.match(r"\d{1,3}(\.\d{3})+(?![\d.])", _total(draft)) is not None


def amount_comma(draft: InvoiceDraft) -> bool:
    raw = _total(draft)
    return re.match(r"\d{1,3}(,\d{3})+(?![\d,])", raw) is not None and "." not in raw


def marker_dong(draft: InvoiceDraft) -> bool:
    return _total(draft).endswith(" đ")


def marker_vnd(draft: InvoiceDraft) -> bool:
    return _total(draft).endswith(" VND")


def marker_vnde(draft: InvoiceDraft) -> bool:
    return _total(draft).endswith(" VNĐ")


def marker_usd(draft: InvoiceDraft) -> bool:
    return _total(draft).endswith(" USD")


def marker_none(draft: InvoiceDraft) -> bool:
    return not any(ch.isalpha() for ch in _total(draft))


def foreign_decimals(draft: InvoiceDraft) -> bool:
    return re.search(r"\d[\d,]*\.\d{2}", must_raw(draft, SUBTOTAL)) is not None


def usd(draft: InvoiceDraft) -> bool:
    return value_of(draft, CURRENCY) == "USD"


def no_currency_line(draft: InvoiceDraft) -> bool:
    """No currency line; a currency field only where its marker is printed on the total."""
    if any("tiền tệ" in text or "Loại tiền" in text for text in texts_of(draft)):
        return False
    found = first_field(draft, CURRENCY)
    return found is None or found[2].raw in _total(draft)


def discount(draft: InvoiceDraft) -> bool:
    return any_text(draft, "Chiết khấu thương mại")


def distract_lookup(draft: InvoiceDraft) -> bool:
    return any_text(draft, "Mã tra cứu", "XXXX")


def distract_bank(draft: InvoiceDraft) -> bool:
    return any_text(draft, "Số tài khoản", "XXXX")


def distract_phone(draft: InvoiceDraft) -> bool:
    return any_text(draft, "Điện thoại", "XXXX")


def two_pages(draft: InvoiceDraft) -> bool:
    found = first_field(draft, TOTAL)
    return len(draft.pages) == 2 and found is not None and found[0] == 2


def words_capital(draft: InvoiceDraft) -> bool:
    return must_raw(draft, AMOUNT_IN_WORDS)[:1].isupper()


def words_period(draft: InvoiceDraft) -> bool:
    raw = must_raw(draft, AMOUNT_IN_WORDS)
    return any(placed.text.endswith(raw + ".") for _, placed in placed_texts(draft))


def payment_method(draft: InvoiceDraft) -> bool:
    return any(text == f"{PAYMENT} TM/CK" for text in texts_of(draft))


def signature(draft: InvoiceDraft) -> bool:
    texts = texts_of(draft)
    return all(item in texts for item in (SIGN_BUYER, SIGN_SELLER, SIGN_HINT))


def signing_date(draft: InvoiceDraft) -> bool:
    """The seller's signer is named, and the signing day is not the issue day."""
    seller = must_raw(draft, SELLER_NAME)
    texts = texts_of(draft)
    if not any(text.startswith(SIGNED_BY) and seller in text for text in texts):
        return False
    issue = issue_day(draft)
    for text in texts:
        match = SLASH_DATE.search(text)
        if text.startswith(SIGNED_ON) and match is not None:
            day, month, year = (int(part) for part in match.groups())
            return (day, month, year) != (issue.day, issue.month, issue.year)
    return False


def provider_line(draft: InvoiceDraft) -> bool:
    seller = must_raw(draft, SELLER_NAME)
    return any(
        text.startswith(PROVIDER) and "MST:" in text and seller not in text
        for text in texts_of(draft)
    )


def buyer_person_line(draft: InvoiceDraft) -> bool:
    """A person line above the company's name line (the person may be empty)."""
    found = first_field(draft, BUYER_NAME)
    if found is None:
        return False
    person_lines = [
        placed
        for number, placed in placed_texts(draft)
        if number == found[0] and placed.text.startswith("Họ tên người mua") and not placed.fields
    ]
    return any(line.baseline < found[1].baseline for line in person_lines)
