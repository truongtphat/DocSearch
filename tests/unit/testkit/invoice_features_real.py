"""Feature checks of the realistic tuning invoices (M15-T32): labels, heading, form and totals.

One predicate per tag, read from the drawn draft (the placed texts, their baselines and the rules),
never from the PDF. A predicate is true when the feature is visible on the draft. ``CHECKS`` in
``invoice_features`` merges these with ``invoice_features_real_table``,
``invoice_features_real_parties``
and ``invoice_features_real_blocks``.
"""

from __future__ import annotations

from typing import Final

from docsearch_testkit.field_truth import INVOICE_NUMBER, ISSUE_DATE, SELLER_NAME
from docsearch_testkit.invoice_content import InvoiceDraft
from docsearch_testkit.invoice_page import PlacedText
from docsearch_testkit.pdf_bytes import MARGIN, PAGE_RECT
from tests.unit.testkit.invoice_feature_base import (
    Check,
    boxed_rules,
    fields_named,
    placed_texts,
)

RIGHT: Final = float(PAGE_RECT.width - MARGIN)
LINE: Final = 14.0
TOLERANCE: Final = 0.5
LOGO_EDGE: Final = 100.0
LABEL_EDGE: Final = 120.0
VALUE_COLUMN: Final = 200.0
NAME_MIN: Final = 60
NAME_MAX: Final = 90
PUNCTUATION: Final = frozenset(",-()&")


def _placed(draft: InvoiceDraft) -> list[PlacedText]:
    return [placed for _, placed in placed_texts(draft)]


def _exact(draft: InvoiceDraft, text: str) -> list[PlacedText]:
    return [placed for placed in _placed(draft) if placed.text == text]


def _prefixed(draft: InvoiceDraft, prefix: str) -> list[PlacedText]:
    return [placed for placed in _placed(draft) if placed.text.startswith(prefix)]


def _baseline(draft: InvoiceDraft, text: str) -> float | None:
    found = _exact(draft, text)
    return found[0].baseline if found else None


def _same_line(first: PlacedText, second: PlacedText) -> bool:
    return abs(first.baseline - second.baseline) < TOLERANCE


def _below(label: PlacedText, value: PlacedText) -> bool:
    """True when ``value`` is one line under ``label``, starting at the same left edge."""
    return (
        abs(value.baseline - label.baseline - LINE) < TOLERANCE
        and abs(value.x - label.x) < TOLERANCE
    )


def _field_texts(draft: InvoiceDraft, name: str) -> list[PlacedText]:
    return [placed for _, placed, _ in fields_named(draft, name)]


def title_two_lines(draft: InvoiceDraft) -> bool:
    """The title on two lines: HÓA ĐƠN, then GIÁ TRỊ GIA TĂNG below it."""
    first = _baseline(draft, "HÓA ĐƠN")
    second = _baseline(draft, "GIÁ TRỊ GIA TĂNG")
    return first is not None and second is not None and first < second


def vat_subtitle(draft: InvoiceDraft) -> bool:
    """The English title line (VAT INVOICE) under the title."""
    return bool(_exact(draft, "(VAT INVOICE)"))


def form_serial_dash(draft: InvoiceDraft) -> bool:
    """Form and serial written as "Mẫu số - Ký hiệu: 1C26TAB"."""
    return bool(_prefixed(draft, "Mẫu số - Ký hiệu:"))


def number_en_label(draft: InvoiceDraft) -> bool:
    """The number with its English label: "Số (No.)"."""
    return bool(_prefixed(draft, "Số (No.)"))


def date_under_title(draft: InvoiceDraft) -> bool:
    """The issue date in words on a line of its own: "Ngày 05 tháng 03 năm 2026"."""
    return any(
        placed.text.startswith("Ngày ") and not placed.text.startswith(("Ngày (", "Ngày lập"))
        for placed in _placed(draft)
    )


def label_no_colon(draft: InvoiceDraft) -> bool:
    """A label written without a colon, its value a gap to the right."""
    return bool(_exact(draft, "Mã số thuế"))


def label_english_line(draft: InvoiceDraft) -> bool:
    """A label with its English form under it; the value stands beside the English form."""
    for english in _exact(draft, "(Tax code)"):
        labels = [p for p in _exact(draft, "Mã số thuế") if _below(p, english)]
        beside = [
            p for p in _placed(draft) if _same_line(p, english) and p.x > english.x and p.fields
        ]
        if labels and beside:
            return True
    return False


def label_above_value(draft: InvoiceDraft) -> bool:
    """A value written alone under its label, starting at the label's left edge."""
    for placed in _placed(draft):
        if not placed.fields or placed.text != placed.fields[0].raw:
            continue
        if any(_below(label, placed) for label in _placed(draft) if not label.fields):
            return True
    return False


def label_column(draft: InvoiceDraft) -> bool:
    """Labels in a left column, values in a right column on the same lines."""
    return any(
        value.x >= VALUE_COLUMN - TOLERANCE
        and value.x <= VALUE_COLUMN + TOLERANCE
        and any(label.x < LABEL_EDGE and _same_line(label, value) for label in _placed(draft))
        for value in _placed(draft)
    )


def labels_right_aligned(draft: InvoiceDraft) -> bool:
    """Labels that end at one column on the right, each amount right of its label."""
    labels = [placed for placed in _placed(draft) if not placed.fields]
    values = [placed for placed in _placed(draft) if placed.fields]
    for label in labels:
        same_edge = [other for other in labels if abs(other.right - label.right) < TOLERANCE]
        if len(same_edge) < 2:
            continue
        if any(_same_line(label, value) and value.x > label.right for value in values):
            return True
    return False


def dotted_leader(draft: InvoiceDraft) -> bool:
    """A dotted line between a label and its value: "Mã số thuế: ........ 0101..."."""
    return any("........" in placed.text for placed in _placed(draft))


def date_after_lap(draft: InvoiceDraft) -> bool:
    """The label "Ngày lập" with the date on the same line, written after it."""
    for label in _exact(draft, "Ngày lập"):
        if any(
            _same_line(label, date) and date.x > label.x for date in _field_texts(draft, ISSUE_DATE)
        ):
            return True
    return False


def date_bilingual_words(draft: InvoiceDraft) -> bool:
    """The date with English words in brackets, "Ngày (Date) 05 tháng (month) 03 năm (year)"."""
    return any(placed.text.startswith("Ngày (Date) ") for placed in _placed(draft)) and any(
        "(month)" in piece.raw for _, _, piece in fields_named(draft, ISSUE_DATE)
    )


def title_left_logo(draft: InvoiceDraft) -> bool:
    """A logo box at the left edge and the title beside it, to the right of the box."""
    titles = _exact(draft, "HÓA ĐƠN")
    return any(
        rule.x0 < LOGO_EDGE and any(title.x > rule.x1 for title in titles)
        for rule in boxed_rules(draft)
    )


def copy_line(draft: InvoiceDraft) -> bool:
    """The copy line under the title: "(Bản thể hiện của hóa đơn điện tử)"."""
    return bool(_exact(draft, "(Bản thể hiện của hóa đơn điện tử)"))


def series_label(draft: InvoiceDraft) -> bool:
    """The series with its English label: "Ký hiệu (Series)"."""
    return bool(_prefixed(draft, "Ký hiệu (Series)"))


def form_one(draft: InvoiceDraft) -> bool:
    """The form written as "Mẫu: 1"."""
    return bool(_prefixed(draft, "Mẫu: "))


def number_boxed(draft: InvoiceDraft) -> bool:
    """The number alone inside a box, the box under the label "Số (No.)"."""
    numbers = _field_texts(draft, INVOICE_NUMBER)
    inside = any(
        rule.x0 <= number.x and number.right <= rule.x1 and rule.y0 <= number.baseline <= rule.y1
        for rule in boxed_rules(draft)
        for number in numbers
    )
    return inside and bool(_prefixed(draft, "Số (No.)"))


def seller_above_title(draft: InvoiceDraft) -> bool:
    """The seller's name written above the title."""
    title = _baseline(draft, "HÓA ĐƠN")
    sellers = _field_texts(draft, SELLER_NAME)
    return title is not None and bool(sellers) and sellers[0].baseline < title


def authority_code_line(draft: InvoiceDraft) -> bool:
    """A line "Mã của cơ quan thuế:" with the tax authority's code of letters and digits."""
    return bool(_prefixed(draft, "Mã của cơ quan thuế:"))


def _label_checks() -> dict[str, Check]:
    return {
        "title_two_lines": title_two_lines,
        "vat_subtitle": vat_subtitle,
        "form_serial_dash": form_serial_dash,
        "number_en_label": number_en_label,
        "date_under_title": date_under_title,
        "label_no_colon": label_no_colon,
        "label_english_line": label_english_line,
        "label_above_value": label_above_value,
        "label_column": label_column,
        "labels_right_aligned": labels_right_aligned,
        "dotted_leader": dotted_leader,
        "date_after_lap": date_after_lap,
        "date_bilingual_words": date_bilingual_words,
        "title_left_logo": title_left_logo,
        "copy_line": copy_line,
        "series_label": series_label,
        "form_one": form_one,
        "number_boxed": number_boxed,
        "seller_above_title": seller_above_title,
        "authority_code_line": authority_code_line,
    }


LABEL_CHECKS: Final[dict[str, Check]] = _label_checks()
