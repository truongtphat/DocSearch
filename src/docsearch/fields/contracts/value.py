"""Contract value and currency (M15-T08): the amount after a value label, and its currency word.

An amount is a candidate when it stands on the line of a value label ("Tổng giá trị hợp đồng là",
"Giá trị hợp đồng: USD", "Tổng tiền thuê trong thời hạn:"), with only linking words ("là", "bằng",
a currency word) between the label and the amount, and no word of another amount before it on the
line (deposit, advance, penalty, salary, unit price, VAT part, limits). An amount with no label is
never the contract value. The amount in words after it ("Bằng chữ") is a second reading: the same
value agrees, a different one does not. Other candidates with another value are rivals.

The currency is the word that stands at the amount. It is ``sure`` only when the words, if any,
name the same currency (``judge`` with that agreement). Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Final

from docsearch.domain.document_fields import ReadField
from docsearch.domain.document_lists import CONTRACT_VALUE, CURRENCY
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import (
    ContractContext,
    PageFinds,
    folded_before,
    line_at,
)
from docsearch.fields.contracts.labels import (
    NOT_VALUE_WORDS,
    VALUE_LABELS,
    VALUE_LINK_WORDS,
    VALUE_REMARK_RE,
)
from docsearch.fields.finders import AmountFound, Found
from docsearch.fields.finders.base import make_found
from docsearch.fields.finders.currency import currency_pattern
from docsearch.fields.matching import fold

WORDS_WINDOW: Final = 80  # characters after an amount in which its "Bằng chữ" reading may start
_LINK_RE: Final = re.compile(
    r"[ \t]*(?:(?:" + "|".join(re.escape(fold(word)) for word in VALUE_LINK_WORDS) + r")[ \t]*)*"
)
_CURRENCY_AFTER_RE: Final = re.compile(
    r"[ \t]*(?:viet nam[ \t]+)?\(?[ \t]*(" + currency_pattern() + r")"
)
_CURRENCY_BEFORE_RE: Final = re.compile(r"(" + currency_pattern() + r")[ \t]*$")
_BEFORE_WINDOW: Final = 12
# After the amount and its currency: a price for one unit or one period ("đồng/tháng", "mỗi năm").
_PER_UNIT_RE: Final = re.compile(
    r"\s*(?:" + currency_pattern() + r")?\s*(?:/\s*[a-z]|(?:moi|mot|hang|per)\s+[a-z])"
)
_REMARK_RE: Final = re.compile(VALUE_REMARK_RE)
# A label is taken out of the words before its amount, the longest first ("tổng giá trị sau thuế"
# before "tổng giá trị").
_FOLDED_VALUE_LABELS: Final = tuple(
    sorted((fold(label) for label in VALUE_LABELS), key=len, reverse=True)
)
_FOLDED_NOT_VALUE_WORDS: Final = tuple(fold(word) for word in NOT_VALUE_WORDS)
# The tax-inclusive words that follow a total: "đã gồm thuế", "đã bao gồm VAT", "sau thuế". Only
# at the start of the words after the label, so "chưa gồm thuế" still blocks the amount.
_TAX_INCLUDED_RE: Final = re.compile(r"^\s*(?:da )?(?:bao )?gom (?:thue|vat)|^\s*sau thue")


def _without_remarks(folded: str) -> str:
    """The folded text with each bracketed remark removed: "(đã bao gồm VAT)" is no word of an
    amount, so a VAT note after the label does not stop the total from being the value."""
    return _REMARK_RE.sub(" ", folded).replace(":", " ")


def _linked(pf: PageFinds, amount: AmountFound) -> bool:
    """True when a value label stands on the amount's line, linked to it by linking words only.

    A price for one unit or one period is no contract value, whatever its label.
    """
    line = line_at(pf.lines, amount.span.start)
    if line is None or _PER_UNIT_RE.match(fold(line.text), amount.span.end - line.start):
        return False
    prefix = _without_remarks(folded_before(pf.page, line, amount.span.start))
    for label in _FOLDED_VALUE_LABELS:
        prefix = prefix.replace(label, " ")
    prefix = _TAX_INCLUDED_RE.sub(" ", prefix, count=1)
    if any(word in prefix for word in _FOLDED_NOT_VALUE_WORDS):
        return False
    for start, _end in pf.value_passages:
        if start > amount.span.start or start < line.start:
            continue
        between = _without_remarks(fold(pf.page.text[start : amount.span.start]))
        between = _TAX_INCLUDED_RE.sub(" ", between, count=1)
        if _LINK_RE.fullmatch(between) is not None:
            return True
    return False


def _candidates(ctx: ContractContext) -> list[tuple[PageFinds, AmountFound]]:
    return [(pf, amount) for pf in ctx.pages for amount in pf.amounts if _linked(pf, amount)]


def _words_after(pf: PageFinds, amount: AmountFound) -> AmountFound | None:
    """The amount in words that follows ``amount`` within the window, or None."""
    for words in pf.words:
        if amount.span.end <= words.span.start <= amount.span.end + WORDS_WINDOW:
            return words
    return None


def _value_agrees(words: AmountFound | None, amount: AmountFound) -> bool | None:
    """True when the words give the same value, False when they differ, None with no words."""
    if words is None:
        return None
    return words.value == amount.value


def _currency_span(pf: PageFinds, amount: AmountFound) -> tuple[int, int] | None:
    """Offsets of the currency word that stands at the amount, after it or before it."""
    folded = fold(pf.page.text)
    after = _CURRENCY_AFTER_RE.match(folded, amount.span.end)
    if after is not None:
        return after.span(1)
    window_start = max(0, amount.span.start - _BEFORE_WINDOW)
    before = _CURRENCY_BEFORE_RE.search(folded, window_start, amount.span.start)
    return None if before is None else before.span(1)


def _currency_found(pf: PageFinds, amount: AmountFound) -> Found | None:
    span = _currency_span(pf, amount)
    if span is None or not amount.currency:
        return None
    return make_found(amount.currency, pf.page, span[0], span[1], amount.doubts)


def _value_field(
    ctx: ContractContext, pf: PageFinds, main: AmountFound, rivals: list[AmountFound]
) -> ReadField:
    words = _words_after(pf, main)
    level, reasons = judge(
        main,
        source=ctx.source,
        labelled=True,
        rivals=rivals,
        agrees=_value_agrees(words, main),
    )
    return to_field(CONTRACT_VALUE, main, level, reasons)


def _currency_field(
    ctx: ContractContext, pf: PageFinds, main: AmountFound, others: Sequence[AmountFound]
) -> ReadField | None:
    found = _currency_found(pf, main)
    if found is None:
        return None
    words = _words_after(pf, main)
    agrees = None if words is None else words.currency == main.currency
    level, reasons = judge(
        found,
        source=ctx.source,
        labelled=True,
        rivals=[_as_found(item) for item in others if item.currency != main.currency],
        agrees=agrees,
    )
    return to_field(CURRENCY, found, level, reasons)


def _as_found(item: AmountFound) -> Found:
    """A rival as a find of its currency, so that ``judge`` can compare the currencies."""
    return Found(value=item.currency, raw=item.raw, page=item.page, span=item.span, doubts=())


def read_value(ctx: ContractContext) -> list[ReadField]:
    """The contract value and its currency, from the first labelled amount of the contract."""
    candidates = _candidates(ctx)
    if not candidates:
        return []
    pf, main = candidates[0]
    rivals = [amount for _page, amount in candidates[1:] if amount.value != main.value]
    fields = [_value_field(ctx, pf, main, rivals)]
    others = [amount for _page, amount in candidates[1:]]
    currency = _currency_field(ctx, pf, main, others)
    if currency is not None:
        fields.append(currency)
    return fields
