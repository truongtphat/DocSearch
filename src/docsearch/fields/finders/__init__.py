"""Value finders for the contract and invoice readers (M15-T05): dates, amounts, codes, parties.

Each finder reads the page text and returns ``Found`` values with their exact span; the readers
that pick the right value for each field are built on top of them (M15-T08). Matching is on the
folded text, values are read from the original. Layer: infrastructure (fields).
"""

from __future__ import annotations

from docsearch.fields.finders.amounts import find_amount_in_words, find_amounts
from docsearch.fields.finders.base import AmountFound, Found, Line, page_lines_at
from docsearch.fields.finders.codes import find_numbers, find_tax_codes
from docsearch.fields.finders.dates import find_dates
from docsearch.fields.finders.labels import LabelHit, after_label
from docsearch.fields.finders.parties import PartyBlock, find_parties

__all__ = [
    "AmountFound",
    "Found",
    "LabelHit",
    "Line",
    "PartyBlock",
    "after_label",
    "find_amount_in_words",
    "find_amounts",
    "find_dates",
    "find_numbers",
    "find_parties",
    "find_tax_codes",
    "page_lines_at",
]
