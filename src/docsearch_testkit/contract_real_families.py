"""The realistic tuning contracts (M15-T46): names, split and feature tags in one place.

Eighteen contracts (two of each kind: sale, service, works, lease, transport, consulting,
employment, framework, appendix) and three look-alikes, all tuning. Each contract family names the
features its draws show (``REAL_TAGS``); ``tests/unit/testkit/test_contract_real.py`` proves that
each tag is in two or more families. They come last in ``ALL_FAMILIES`` so no other document
changes, and their names join ``NOT_LEARNED_YET``.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from typing import Final

from docsearch_testkit.contract_parts import Draft, Family
from docsearch_testkit.contract_real_appendix import APPENDIX_CONTRACTS
from docsearch_testkit.contract_real_consulting import CONSULTING_CONTRACTS
from docsearch_testkit.contract_real_employment import EMPLOYMENT_CONTRACTS
from docsearch_testkit.contract_real_frameworks import FRAMEWORK_CONTRACTS
from docsearch_testkit.contract_real_goods import GOODS_CONTRACTS
from docsearch_testkit.contract_real_lease import LEASE_CONTRACTS
from docsearch_testkit.contract_real_look import LOOK_ALIKES
from docsearch_testkit.contract_real_moves import TRANSPORT_CONTRACTS
from docsearch_testkit.contract_real_services import SERVICE_CONTRACTS
from docsearch_testkit.contract_real_works import WORKS_CONTRACTS
from docsearch_testkit.field_truth import Split

REAL_TAGS: Final[dict[str, str]] = {
    "real_sale_goods": (
        "national_heading number_right date_below_title basis_long licence_number law_number "
        "party_bracket party_letter_first party_role_first name_below name_two_lines "
        "tax_label_full bank_line value_table value_words dur_date_to_date pay_advance_rest "
        "delivery_period warranty_period"
    ),
    "real_sale_supply": (
        "date_above_title number_below basis_short licence_number party_plain party_letter_first "
        "party_same_line name_label tax_label_short authorisation value_labelled value_words "
        "unit_prices dur_words_digits dur_from_signing pay_days_after_invoice deposit_near_payment "
        "warranty_period"
    ),
    "real_service_it": (
        "letterhead number_left today_line basis_short law_number party_bracket party_role_first "
        "name_below party_letter_only name_label tax_label_full bilingual_heading value_sentence "
        "value_words "
        "dur_words_digits pay_days_after_invoice pay_one_sentence warranty_period"
    ),
    "real_service_ads": (
        "date_above_title number_below basis_long law_number licence_number party_bracket "
        "party_letter_first name_heading party_plain party_role_first name_two_lines "
        "tax_label_short bank_line value_labelled value_words dur_date_to_date pay_instalments "
        "deposit_near_payment"
    ),
    "real_works_repair": (
        "national_heading number_right date_below_title basis_long law_number licence_number "
        "party_bracket party_letter_first party_role_first name_below name_label tax_label_full "
        "value_table value_words dur_until_done pay_instalments warranty_period delivery_period"
    ),
    "real_works_power": (
        "number_left date_above_title basis_short licence_number party_plain party_letter_first "
        "name_heading tax_label_short tax_label_full bank_line party_same_line value_sentence "
        "value_words dur_words_digits dur_from_signing pay_advance_rest warranty_period"
    ),
    "real_lease_office": (
        "national_heading number_right today_line basis_long law_number authorisation "
        "party_bracket party_role_first party_letter_first name_below name_heading tax_label_full "
        "value_labelled value_words unit_prices dur_words_digits pay_one_sentence "
        "deposit_near_payment"
    ),
    "real_lease_storage": (
        "number_below date_below_title basis_short licence_number party_plain party_role_first "
        "party_letter_only name_below name_label tax_label_short value_sentence value_words "
        "dur_date_to_date pay_one_sentence delivery_period"
    ),
    "real_transport_container": (
        "national_heading number_left date_above_title basis_long law_number licence_number "
        "party_bracket party_letter_first party_role_first name_below name_two_lines "
        "tax_label_full value_labelled value_words unit_prices dur_until_done "
        "pay_days_after_invoice deposit_near_payment delivery_period"
    ),
    "real_transport_road": (
        "letterhead number_below today_line basis_short law_number licence_number party_same_line "
        "party_plain party_letter_first name_label tax_label_short tax_label_full value_sentence "
        "value_words dur_words_digits pay_advance_rest delivery_period"
    ),
    "real_consulting_invest": (
        "national_heading number_right date_below_title basis_long law_number licence_number "
        "party_bracket party_letter_first party_role_first name_below bilingual_heading "
        "tax_label_full authorisation value_table value_words unit_prices dur_until_done "
        "pay_instalments"
    ),
    "real_consulting_quality": (
        "letterhead number_left date_above_title basis_short law_number party_plain "
        "party_letter_first party_role_first name_label name_below tax_label_short value_sentence "
        "value_words unit_prices dur_words_digits dur_from_signing pay_days_after_invoice "
        "warranty_period delivery_period"
    ),
    "real_employment_fixed": (
        "national_heading number_right today_line basis_short law_number party_bracket "
        "party_letter_first party_role_first name_heading name_below tax_label_full authorisation "
        "dur_words_digits dur_date_to_date pay_one_sentence deposit_near_payment"
    ),
    "real_employment_trial": (
        "number_below date_below_title basis_short law_number licence_number party_plain "
        "party_letter_first party_letter_only name_label name_below tax_label_short "
        "dur_words_digits dur_from_signing pay_instalments"
    ),
    "real_framework_supply": (
        "national_heading number_right date_below_title basis_long law_number licence_number "
        "party_plain party_role_first party_bracket party_letter_first name_heading name_below "
        "tax_label_full value_per_order unit_prices dur_words_digits dur_from_signing "
        "pay_days_after_invoice delivery_period warranty_period"
    ),
    "real_framework_service": (
        "letterhead number_below today_line basis_short licence_number party_same_line "
        "party_plain party_letter_first name_heading tax_label_short authorisation "
        "value_per_order unit_prices dur_date_to_date pay_advance_rest deposit_near_payment"
    ),
    "real_appendix_goods": (
        "number_left date_above_title basis_short appendix_reference party_plain "
        "party_letter_first name_label party_bracket name_below tax_label_full tax_label_short "
        "value_table value_words unit_prices dur_date_to_date pay_one_sentence delivery_period "
        "warranty_period"
    ),
    "real_appendix_service": (
        "national_heading number_right today_line basis_long appendix_reference party_role_first "
        "party_bracket name_two_lines name_heading party_letter_first tax_label_full "
        "value_labelled value_words dur_words_digits pay_instalments law_number warranty_period"
    ),
}


def _family(name: str, build: Callable[[random.Random], Draft]) -> Family:
    return Family(name=name, split=Split.TUNING, build=build)


REAL_CONTRACTS: Final[tuple[Family, ...]] = tuple(
    _family(name, build)
    for name, build in (
        *GOODS_CONTRACTS,
        *SERVICE_CONTRACTS,
        *FRAMEWORK_CONTRACTS,
        *APPENDIX_CONTRACTS,
        *WORKS_CONTRACTS,
        *LEASE_CONTRACTS,
        *TRANSPORT_CONTRACTS,
        *CONSULTING_CONTRACTS,
        *EMPLOYMENT_CONTRACTS,
    )
)
REAL_LOOK_ALIKES: Final[tuple[Family, ...]] = tuple(
    _family(name, build) for name, build in LOOK_ALIKES
)
REAL_FAMILIES: Final[tuple[Family, ...]] = (*REAL_CONTRACTS, *REAL_LOOK_ALIKES)
