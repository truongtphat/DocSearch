"""Feature checks of the parties, the form numbers, the dates and the table (M15-T19).

Each function takes a drawn draft and tells whether the feature is on it. See
``invoice_feature_base`` for the helpers. The figures and closing parts are in
``invoice_features_totals``.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch_testkit.field_truth import (
    BUYER_NAME,
    BUYER_TAX_CODE,
    INVOICE_FORM,
    INVOICE_NUMBER,
    INVOICE_SERIAL,
    ISSUE_DATE,
    SELLER_NAME,
    SELLER_TAX_CODE,
)
from docsearch_testkit.invoice_content import OLD_PAPERS, InvoiceDraft, spaced_code
from docsearch_testkit.invoice_page import PlacedText
from docsearch_testkit.invoice_parts import DEFAULT_COLUMNS
from docsearch_testkit.invoice_wordings import COLUMN_NUMBERS, SIGN_HINT
from tests.unit.testkit.invoice_feature_base import (
    BESIDE_X,
    TOLERANCE,
    any_text,
    boxed_rules,
    first_field,
    issue_day,
    must_raw,
    party_fields,
    placed_texts,
    raw_of,
    texts_of,
)

RIGHT_EDGE: Final = 539.0
IDS: Final = (INVOICE_FORM, INVOICE_SERIAL, INVOICE_NUMBER)
NUMBER_TEXT: Final = re.compile(r"[\d.,]+")


def seller_above(draft: InvoiceDraft) -> bool:
    seller, buyer = first_field(draft, SELLER_NAME), first_field(draft, BUYER_NAME)
    if seller is None or buyer is None:
        return False
    return seller[0] == buyer[0] and seller[1].baseline < buyer[1].baseline


def seller_beside(draft: InvoiceDraft) -> bool:
    seller, buyer = first_field(draft, SELLER_NAME), first_field(draft, BUYER_NAME)
    if seller is None or buyer is None:
        return False
    return (
        seller[0] == buyer[0]
        and abs(seller[1].baseline - buyer[1].baseline) < TOLERANCE
        and buyer[1].x > seller[1].x
    )


def label_left(draft: InvoiceDraft) -> bool:
    return any(placed.text != piece.raw for placed, piece in party_fields(draft))


def label_above(draft: InvoiceDraft) -> bool:
    fields = party_fields(draft)
    return bool(fields) and all(placed.text == piece.raw for placed, piece in fields)


def letterhead(draft: InvoiceDraft) -> bool:
    """The seller's name stands alone on its line, above the tax code line."""
    seller = first_field(draft, SELLER_NAME)
    if seller is None:
        return False
    placed, piece = seller[1], seller[2]
    return placed.text == piece.raw and any_text(draft, "Mã số thuế:")


def name_on_heading(draft: InvoiceDraft) -> bool:
    """The seller's name is on the line of its heading (no separate name line)."""
    seller = first_field(draft, SELLER_NAME)
    if seller is None:
        return False
    placed, piece = seller[1], seller[2]
    return placed.text != piece.raw and placed.text.endswith(piece.raw)


def boxes(draft: InvoiceDraft) -> bool:
    return bool(boxed_rules(draft))


def no_box(draft: InvoiceDraft) -> bool:
    return not boxed_rules(draft)


def _id_texts(draft: InvoiceDraft) -> tuple[PlacedText, PlacedText, PlacedText] | None:
    """The placed texts of form, serial and number (form and serial may be one text)."""
    form, serial, number = (first_field(draft, name) for name in IDS)
    if form is None or serial is None or number is None:
        return None
    return form[1], serial[1], number[1]


def joined_serial(draft: InvoiceDraft) -> bool:
    """Form and serial are one value: their passages are one text, form before serial."""
    form, serial = raw_of(draft, INVOICE_FORM), raw_of(draft, INVOICE_SERIAL)
    if form is None or serial is None:
        return False
    return any(
        {piece.name for piece in placed.fields} >= {INVOICE_FORM, INVOICE_SERIAL}
        and f"{form}{serial}" in placed.text
        for _, placed in placed_texts(draft)
    )


def ids_line(draft: InvoiceDraft) -> bool:
    texts = _id_texts(draft)
    if texts is None:
        return False
    form, serial, number = texts
    if not form.baseline == serial.baseline == number.baseline:
        return False
    if form is serial:
        return form.x < number.x
    return form.x < serial.x < number.x


def ids_stacked(draft: InvoiceDraft) -> bool:
    texts = _id_texts(draft)
    if texts is None:
        return False
    rights = {round(item.right, 0) for item in texts}
    lines = {item.baseline for item in texts}
    return len(rights) == 1 and len(lines) >= 2 and min(rights) > BESIDE_X


def ids_box(draft: InvoiceDraft) -> bool:
    texts = _id_texts(draft)
    if texts is None:
        return False
    for rule in boxed_rules(draft):
        inside = all(
            rule.x0 <= item.x and item.right <= rule.x1 and rule.y0 <= item.baseline <= rule.y1
            for item in texts
        )
        if inside:
            return True
    return False


def zeros(draft: InvoiceDraft) -> bool:
    raw = must_raw(draft, INVOICE_NUMBER)
    return len(raw) == 8 and raw.startswith("0")


def no_zeros(draft: InvoiceDraft) -> bool:
    raw = must_raw(draft, INVOICE_NUMBER)
    return raw == str(int(raw)) and not raw.startswith("0")


def old_form(draft: InvoiceDraft) -> bool:
    """One of the paper forms, and an issue date in the year of its serial."""
    form, serial = must_raw(draft, INVOICE_FORM), must_raw(draft, INVOICE_SERIAL)
    day = issue_day(draft)
    return any(
        form == paper.form and serial == paper.serial and day.year == paper.year
        for paper in OLD_PAPERS
    )


def wrapped_address(draft: InvoiceDraft) -> bool:
    return any(
        placed.text.startswith("Địa chỉ") and placed.text.endswith(",") and not placed.fields
        for _, placed in placed_texts(draft)
    )


def personal_buyer(draft: InvoiceDraft) -> bool:
    return first_field(draft, BUYER_TAX_CODE) is None and any_text(draft, "không có")


def branch(draft: InvoiceDraft) -> bool:
    return must_raw(draft, SELLER_TAX_CODE).endswith("-001")


def tax_plain(draft: InvoiceDraft) -> bool:
    found = first_field(draft, SELLER_TAX_CODE)
    assert found is not None
    return found[2].raw == str(found[2].value) and " " not in found[2].raw


def tax_spaced(draft: InvoiceDraft) -> bool:
    found = first_field(draft, SELLER_TAX_CODE)
    assert found is not None
    return found[2].raw == spaced_code(str(found[2].value))


def slash_labels(draft: InvoiceDraft) -> bool:
    return any_text(draft, "Mã số thuế / Tax code")


def bilingual(draft: InvoiceDraft) -> bool:
    return any_text(draft, "(Tax code)")


def vi_only(draft: InvoiceDraft) -> bool:
    """No bilingual label: the signature hint "(Ký, ghi rõ họ tên)" is Vietnamese too."""
    texts = [text for text in texts_of(draft) if text != SIGN_HINT]
    return not any("(" in text or "Tax" in text for text in texts)


def column_numbers(draft: InvoiceDraft) -> bool:
    return any(text == COLUMN_NUMBERS for text in texts_of(draft))


def numbers_right(draft: InvoiceDraft) -> bool:
    """Some item amount ends at the right margin of the table."""
    return any(
        placed.x > DEFAULT_COLUMNS.price
        and abs(placed.right - RIGHT_EDGE) < TOLERANCE
        and NUMBER_TEXT.fullmatch(placed.text) is not None
        for _, placed in placed_texts(draft)
    )


def no_unit_column(draft: InvoiceDraft) -> bool:
    texts = texts_of(draft)
    return "ĐVT" not in texts and "Số lượng" in texts


def date_words(draft: InvoiceDraft) -> bool:
    raw = _date_raw(draft)
    return raw.startswith("Ngày ") and "tháng" in raw and "(" not in raw


def date_words_bilingual(draft: InvoiceDraft) -> bool:
    raw = _date_raw(draft)
    return raw.startswith("Ngày (Date) ") and "tháng (month)" in raw and "năm (year)" in raw


def date_slash(draft: InvoiceDraft) -> bool:
    return re.fullmatch(r"\d{2}/\d{2}/\d{4}", _date_raw(draft)) is not None


def date_bilingual(draft: InvoiceDraft) -> bool:
    return any_text(draft, "Ngày (Date): ")


def _date_raw(draft: InvoiceDraft) -> str:
    return must_raw(draft, ISSUE_DATE)
