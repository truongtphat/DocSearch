"""Feature checks of the tuning invoice families (M15-T19): one predicate per tag.

``CHECKS`` maps every tag that a tuning family may carry to its predicate. The predicates are
split by concern: ``invoice_features_parts`` (parties, form numbers, dates, table) and
``invoice_features_totals`` (figures, currency, words, closing parts). The tests require each
predicate to hold for every draw of every family that carries its tag.
"""

from __future__ import annotations

from typing import Final

from tests.unit.testkit import invoice_features_parts as parts
from tests.unit.testkit import invoice_features_totals as totals
from tests.unit.testkit.invoice_feature_base import Check
from tests.unit.testkit.invoice_features_real import LABEL_CHECKS
from tests.unit.testkit.invoice_features_real_blocks import BLOCK_CHECKS
from tests.unit.testkit.invoice_features_real_parties import PARTY_CHECKS
from tests.unit.testkit.invoice_features_real_table import TABLE_CHECKS

CHECKS: Final[dict[str, Check]] = {
    **LABEL_CHECKS,
    **PARTY_CHECKS,
    **BLOCK_CHECKS,
    **TABLE_CHECKS,
    "letterhead": parts.letterhead,
    "seller_above": parts.seller_above,
    "seller_beside": parts.seller_beside,
    "label_left": parts.label_left,
    "label_above": parts.label_above,
    "name_on_heading": parts.name_on_heading,
    "no_box": parts.no_box,
    "boxes": parts.boxes,
    "joined_serial": parts.joined_serial,
    "ids_line": parts.ids_line,
    "ids_stacked": parts.ids_stacked,
    "ids_box": parts.ids_box,
    "zeros": parts.zeros,
    "no_zeros": parts.no_zeros,
    "old_form": parts.old_form,
    "wrapped_address": parts.wrapped_address,
    "personal_buyer": parts.personal_buyer,
    "branch": parts.branch,
    "tax_plain": parts.tax_plain,
    "tax_spaced": parts.tax_spaced,
    "slash_labels": parts.slash_labels,
    "bilingual": parts.bilingual,
    "vi_only": parts.vi_only,
    "column_numbers": parts.column_numbers,
    "numbers_right": parts.numbers_right,
    "no_unit_column": parts.no_unit_column,
    "date_words": parts.date_words,
    "date_words_bilingual": parts.date_words_bilingual,
    "date_slash": parts.date_slash,
    "date_bilingual": parts.date_bilingual,
    "totals_rows": totals.totals_rows,
    "totals_block": totals.totals_block,
    "totals_per_rate": totals.totals_per_rate,
    "rate_on_vat_line": totals.rate_on_vat_line,
    "amount_dot": totals.amount_dot,
    "amount_comma": totals.amount_comma,
    "marker_dong": totals.marker_dong,
    "marker_vnd": totals.marker_vnd,
    "marker_vnde": totals.marker_vnde,
    "marker_usd": totals.marker_usd,
    "marker_none": totals.marker_none,
    "foreign_decimals": totals.foreign_decimals,
    "usd": totals.usd,
    "no_currency_line": totals.no_currency_line,
    "discount": totals.discount,
    "distract_lookup": totals.distract_lookup,
    "distract_bank": totals.distract_bank,
    "distract_phone": totals.distract_phone,
    "two_pages": totals.two_pages,
    "words_capital": totals.words_capital,
    "words_period": totals.words_period,
    "payment_method": totals.payment_method,
    "signature": totals.signature,
    "signing_date": totals.signing_date,
    "provider_line": totals.provider_line,
    "buyer_person_line": totals.buyer_person_line,
}
