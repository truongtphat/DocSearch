"""The votes of the totals (M15-T13): two independent checks of the amounts, and the agreement.

subtotal + VAT = total is one vote on the three amounts; total = the amount in words is one on the
total and the words. ``combine`` gives False when any vote disagrees, True when votes agree, else
None: a value nothing confirms or refutes keeps no vote. Pure, no I/O.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from docsearch.fields.invoices.amounts import Amount
from docsearch.fields.invoices.wording import Words


def combine(votes: Sequence[bool | None]) -> bool | None:
    """False when any reading disagrees, True when one agrees and none disagrees, else None."""
    known = [vote for vote in votes if vote is not None]
    if not known:
        return None
    return all(known)


def sum_check(subtotal: Amount | None, vat: Amount | None, total: Amount | None) -> bool | None:
    """subtotal + VAT = total, when all three are read."""
    if subtotal is None or vat is None or total is None:
        return None
    return subtotal.value + vat.value == total.value


def words_check(total: Amount | None, words: Words | None) -> bool | None:
    """The total = the amount in words, when both are read."""
    if total is None or words is None or words.number is None:
        return None
    return Decimal(words.number) == total.value
