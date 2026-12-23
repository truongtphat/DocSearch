"""Wide contract family, English only (M15-T20): a distribution contract.

The whole paper is in English: a title in capitals, "Contract No.:" below it, "This contract is
made on" for the signing, "The Seller:" and "The Buyer:" party blocks with "Name:" and "Tax code:"
labels, a total contract value in USD, a term in months and "Payment terms" as a label. Traps: a
unit price, a licence valid until a date, the period dates. Every name and code is fictional.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from decimal import Decimal
from typing import Final

from docsearch_testkit import corpus
from docsearch_testkit.contract_parts import (
    CONTRACT,
    CONTRACT_YEARS,
    Draft,
    DraftBuilder,
    Family,
    WrittenDate,
    date_field,
    random_date,
    text_field,
    value_field,
    year_end,
)
from docsearch_testkit.field_truth import (
    CONTRACT_NUMBER,
    CONTRACT_VALUE,
    CURRENCY,
    DURATION,
    END_DATE,
    PARTY_NAME,
    PARTY_ROLE,
    PARTY_TAX_CODE,
    PAYMENT_TERMS,
    SIGNING_DATE,
    START_DATE,
    TITLE,
    Split,
)

MONTHS: Final[tuple[str, ...]] = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
TITLE_EN: Final = "DISTRIBUTION CONTRACT"
PAYMENT_EN: Final = (
    "50% of the contract value within 15 days of signing; the balance within 30 days of delivery."
)
GENERAL_CLAUSES: Final[tuple[str, ...]] = (
    "The seller keeps the products in a dry warehouse until they are delivered to the buyer.",
    "The buyer checks the goods on arrival and reports any damage in writing.",
    "Each party keeps the other party's business information confidential.",
    "Neither party may assign its rights under this agreement without written consent.",
    "Notices are sent by post or by e-mail to the addresses stated in this contract.",
    "This agreement is governed by the laws of the country where the seller is located.",
)


def english_date(value: date) -> WrittenDate:
    """A date written as ``5 March 2026``, with the date it stands for."""
    return WrittenDate(value, f"{value.day} {MONTHS[value.month - 1]} {value.year}")


def distribution(rng: random.Random) -> Draft:
    """Distribution contract in English. Traps: a unit price, a licence date, the delivery."""
    b = DraftBuilder("distribution", Split.TUNING, CONTRACT)
    b.line(TITLE_EN, text_field(TITLE, TITLE_EN))
    signed = random_date(rng, CONTRACT_YEARS)
    number = f"DC-{signed.year % 100}-{rng.randint(1, 9999):04d}"
    b.line(f"Contract No.: {number}", text_field(CONTRACT_NUMBER, number))
    signed_en = english_date(signed)
    b.line(
        f"This contract is made on {signed_en.text} between the parties below.",
        date_field(SIGNING_DATE, signed_en),
    )
    _party_en(b, rng, "The Seller:", 0)
    _party_en(b, rng, "The Buyer:", 1)
    _amount_and_period(b, rng, signed)
    months = rng.choice((12, 18, 24))
    term = f"{months} months"
    b.line(
        f"The term of this agreement is {term}. The licence certificate is valid until "
        "31 December 2027.",
        text_field(DURATION, term),
    )
    b.line(f"Payment terms: {PAYMENT_EN}", text_field(PAYMENT_TERMS, PAYMENT_EN))
    b.line("Article 4. General terms")
    for index in range(1, 25):
        b.line(f"{index}. {GENERAL_CLAUSES[(index + rng.randint(0, 5)) % len(GENERAL_CLAUSES)]}")
    return b.build()


def _amount_and_period(b: DraftBuilder, rng: random.Random, signed: date) -> None:
    """The total contract value in USD, then the period of the agreement."""
    value = Decimal(rng.randint(5_000, 30_000)) * Decimal(100)
    amount = f"USD {value:,.2f}"
    b.line(
        f"Total contract value: {amount}. Unit price of the products: USD 14.50 per carton.",
        value_field(CONTRACT_VALUE, value, amount),
        value_field(CURRENCY, "USD", "USD"),
    )
    start = signed + timedelta(days=1)
    start_en = english_date(start)
    end_en = english_date(year_end(start))
    b.line(
        f"The agreement runs from {start_en.text} to {end_en.text}.",
        date_field(START_DATE, start_en),
        date_field(END_DATE, end_en),
    )


def _party_en(b: DraftBuilder, rng: random.Random, heading: str, index: int) -> None:
    """A party in English: the heading (role with its colon), the name, the tax code."""
    role = heading.rstrip(":")
    name = corpus.company_name(rng)
    tax = corpus.fake_mst(rng)
    b.line(heading, text_field(PARTY_ROLE, role, index))
    b.line(f"Name: {name}", text_field(PARTY_NAME, name, index))
    b.line(f"Tax code: {tax}", text_field(PARTY_TAX_CODE, tax, index))
    b.line(f"Address: {corpus.address(rng)}")


DISTRIBUTION: Final[Family] = Family("distribution", Split.TUNING, distribution)
WIDE_CONTRACTS: Final[tuple[Family, ...]] = (DISTRIBUTION,)
