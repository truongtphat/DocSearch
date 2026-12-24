"""The realistic tuning families (M15-T32): names, split, feature tags and layouts in one place.

Twelve invoice families and three look-alikes, all tuning. Each invoice family names the features
its draws show (``REAL_TAGS``); the feature checks are in ``tests/unit/testkit``. They come last in
``ALL_INVOICE_FAMILIES`` so no other document changes, and their names join ``NOT_LEARNED_YET``.
Every invoice family shows the required blocks of ``invoice_real_blocks`` (title, form, serial,
number, date, both parties, totals, amount in words, signature).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from docsearch.domain.document_fields import DocumentType
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_content import InvoiceFamily, Layout
from docsearch_testkit.invoice_layouts_real import (
    ledger_head,
    logo_title,
    seller_first,
)
from docsearch_testkit.invoice_layouts_real_last import (
    bank_lines,
    label_grid,
    stacked_amounts,
)
from docsearch_testkit.invoice_layouts_real_more import (
    english_labels,
    two_line_names,
    wide_names,
)
from docsearch_testkit.invoice_layouts_real_pages import (
    exempt_mix,
    two_pages_plain,
    two_pages_repeat,
)
from docsearch_testkit.invoice_look_alikes_real import (
    adjustment_minutes,
    list_of_invoices,
    sales_voucher,
)

REAL_TAGS: Final[dict[str, str]] = {
    "real_ledger_head": (
        "title_two_lines vat_subtitle form_serial_dash number_en_label date_under_title "
        "label_no_colon table_head_two_lines table_head_english column_index_row spaced_thousands "
        "no_marker totals_long_labels grid_full payment_method words_capital signature"
    ),
    "real_logo_title": (
        "title_left_logo copy_line series_label form_one number_boxed label_column "
        "date_after_lap comma_thousands marker_dong_word totals_by_rate rate_in_rows frame_page "
        "rate_total_column lookup_line words_capital words_period signature"
    ),
    "real_seller_first": (
        "seller_above_title authority_code_line dotted_leader buyer_no_tax_code buyer_name_blank "
        "name_capitals rate_in_rows totals_by_rate marker_d discount_row rate_total_column "
        "signature signature_valid"
    ),
    "real_wide_names": (
        "name_long_one_line name_punct party_extra_lines item_name_two_lines note_row "
        "marker_vnd_code comma_thousands labels_right_aligned grid_horizontal lookup_line "
        "words_below words_capital signature"
    ),
    "real_english_labels": (
        "label_english_line label_above_value date_bilingual_words table_head_english "
        "column_index_row three_numbers_row marker_vnd_code spaced_thousands grid_full "
        "payment_method words_capital words_period signature signature_valid"
    ),
    "real_two_line_names": (
        "name_two_lines name_long_one_line title_two_lines date_under_title table_head_two_lines "
        "totals_long_labels no_marker discount_row frame_page words_below signature"
    ),
    "real_exempt_mix": (
        "copy_line authority_code_line name_capitals zero_or_dash_vat number_en_label form_one "
        "rate_in_rows grid_full payment_method words_capital signature"
    ),
    "real_two_pages_repeat": (
        "totals_page_two heading_repeated title_two_lines form_serial_dash label_no_colon "
        "table_head_two_lines rate_in_rows marker_dong_word grid_horizontal payment_method "
        "words_capital signature"
    ),
    "real_two_pages_plain": (
        "totals_page_two heading_repeated name_two_lines dotted_leader number_boxed "
        "date_after_lap comma_thousands table_head_english column_index_row note_row grid_full "
        "lookup_line signature"
    ),
    "real_stacked_amounts": (
        "labels_right_aligned marker_d parties_side_by_side party_extra_lines grid_full "
        "signature signature_valid words_capital"
    ),
    "real_bank_lines": (
        "party_extra_lines dotted_leader title_left_logo date_bilingual_words spaced_thousands "
        "marker_vnd_code label_above_value parties_side_by_side grid_horizontal "
        "three_numbers_row payment_method words_capital signature signature_valid"
    ),
    "real_label_grid": (
        "vat_subtitle seller_above_title label_english_line series_label buyer_name_blank "
        "name_punct buyer_no_tax_code item_name_two_lines zero_or_dash_vat rate_in_rows "
        "label_column grid_full words_capital signature"
    ),
}
REAL_LAYOUTS: Final[tuple[tuple[str, Layout], ...]] = (
    ("real_ledger_head", ledger_head),
    ("real_logo_title", logo_title),
    ("real_seller_first", seller_first),
    ("real_wide_names", wide_names),
    ("real_english_labels", english_labels),
    ("real_two_line_names", two_line_names),
    ("real_exempt_mix", exempt_mix),
    ("real_two_pages_repeat", two_pages_repeat),
    ("real_two_pages_plain", two_pages_plain),
    ("real_stacked_amounts", stacked_amounts),
    ("real_bank_lines", bank_lines),
    ("real_label_grid", label_grid),
)
REAL_LOOK_ALIKE_LAYOUTS: Final[tuple[tuple[str, Layout], ...]] = (
    ("real_look_list", list_of_invoices),
    ("real_look_voucher", sales_voucher),
    ("real_look_minutes", adjustment_minutes),
)
REAL_LOOK_ALIKE_NAMES: Final[tuple[str, ...]] = tuple(name for name, _ in REAL_LOOK_ALIKE_LAYOUTS)


def _invoice(name: str, layout: Layout) -> InvoiceFamily:
    return InvoiceFamily(
        name=name,
        split=Split.TUNING,
        doc_type=DocumentType.INVOICE,
        tags=frozenset(REAL_TAGS[name].split()),
        layout=layout,
    )


def _look_alike(name: str, layout: Layout) -> InvoiceFamily:
    return InvoiceFamily(
        name=name,
        split=Split.TUNING,
        doc_type=None,
        tags=frozenset({"look_alike"}),
        layout=layout,
    )


REAL_INVOICES: Final[tuple[InvoiceFamily, ...]] = tuple(
    _invoice(name, layout) for name, layout in REAL_LAYOUTS
)
REAL_LOOK_ALIKES: Final[tuple[InvoiceFamily, ...]] = tuple(
    _look_alike(name, layout) for name, layout in REAL_LOOK_ALIKE_LAYOUTS
)
REAL_FAMILIES: Final[tuple[InvoiceFamily, ...]] = (*REAL_INVOICES, *REAL_LOOK_ALIKES)


def real_names(families: Sequence[InvoiceFamily] = REAL_FAMILIES) -> tuple[str, ...]:
    """The names of the given families, in order."""
    return tuple(family.name for family in families)
