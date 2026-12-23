"""Shared pieces of the wide contract families (M15-T20): party blocks and labelled lines.

Every helper writes a paragraph and its truth together through ``DraftBuilder``, so a passage
that is not in its paragraph is refused. Names, addresses and tax codes are fictional (``corpus``
and the checksum-breaking codes of ``corpus.fake_mst``).
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT_YEARS,
    DraftBuilder,
    DraftField,
    date_field,
    random_date,
    text_field,
    value_field,
    written_date,
)
from docsearch_testkit.field_truth import (
    CONTRACT_VALUE,
    CURRENCY,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    SIGNING_DATE,
)


def party_block(  # noqa: PLR0917 - the four data parts of a party are positional by design
    b: DraftBuilder,
    heading: str,
    role: str,
    name: str,
    tax: str,
    address: str,
    *,
    index: int,
    tax_label: str = "Mã số thuế",
) -> None:
    """A party in blocks: a heading that names the role, the name, the tax code, the address.

    ``role`` is the descriptive role as the truth holds it; it must stand in ``heading``.
    """
    b.line(heading, text_field(PARTY_ROLE, role, index))
    b.line(name, text_field(PARTY_NAME, name, index))
    b.line(f"{tax_label}: {tax}", text_field(PARTY_TAX_CODE, tax, index))
    b.line(f"Địa chỉ: {address}")


def fake_tax(rng: random.Random) -> str:
    """A fictional tax code, spaced or not, that fails the check digit."""
    return corpus.fake_mst(rng)


def signing_line(
    b: DraftBuilder, rng: random.Random, years: Sequence[int] = CONTRACT_YEARS
) -> date:
    """A place and date line ``Thành phố Ví Dụ, ngày ...``; returns the signing date."""
    signed = random_date(rng, years)
    text = written_date(signed, long_form=True)
    b.line(f"Thành phố Ví Dụ, {text.text}.", date_field(SIGNING_DATE, text))
    return signed


def amount_fields(total: Decimal, currency: str, amount_text: str) -> tuple[DraftField, DraftField]:
    """The value and currency fields of an amount written as ``amount_text``."""
    return (
        value_field(CONTRACT_VALUE, total, amount_text),
        value_field(CURRENCY, currency, currency_word(currency)),
    )


def currency_word(currency: str) -> str:
    """The word of a currency as it stands after an amount: ``đồng`` for VND, else the code."""
    return "đồng" if currency == "VND" else currency
