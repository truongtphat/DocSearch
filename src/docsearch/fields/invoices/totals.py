"""The totals of an invoice (M15-T13): subtotal, VAT, total, currency and the amount in words.

The amounts come from ``amounts`` (labels, table total rows, rate lines); the wording from
``wording``; the currency from ``currency``. Two checks give the independent second readings
(``totals_votes``): subtotal + VAT = total confirms the three amounts; total = the amount in words
confirms the total and the words. A disagreement is ``check_failed`` on each value it touches. A
per-rate line is a VAT total only when there is no other VAT line, it is the only rate line, and
subtotal + it = total. A missing amount is never computed. Pure, no I/O. Never log the text passed.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.domain.document_fields import ReadField
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.amounts import (
    Amount,
    AmountReading,
    amount_readings,
    row_readings,
    sales_readings,
)
from docsearch.fields.invoices.context import InvoiceContext, Reading, with_agreement
from docsearch.fields.invoices.currency import currency_lines, currency_readings, marker_readings
from docsearch.fields.invoices.judging import read_field
from docsearch.fields.invoices.summary import summary_readings
from docsearch.fields.invoices.totals_votes import combine, sum_check, words_check
from docsearch.fields.invoices.wording import Words, main_words, words_readings

ORDER: Final[tuple[str, ...]] = (
    names.SUBTOTAL,
    names.VAT_TOTAL,
    names.TOTAL,
    names.CURRENCY,
    names.AMOUNT_IN_WORDS,
)


def _main(items: Sequence[AmountReading]) -> AmountReading | None:
    """The first amount in reading order, or None."""
    return min(items, key=lambda item: item.reading.top_left, default=None)


def _vat_candidates(
    vat: list[AmountReading], subtotal: AmountReading | None, total: AmountReading | None
) -> list[AmountReading]:
    """The VAT readings that may stand: plain VAT lines; else one rate line that adds up."""
    plain = [item for item in vat if not item.rate]
    if plain:
        return plain
    rates = [item for item in vat if item.rate]
    if len(rates) != 1:
        return []
    only = rates[0]
    check = sum_check(
        None if subtotal is None else subtotal.amount,
        only.amount,
        None if total is None else total.amount,
    )
    return rates if check is True else []


def _amount_totals(ctx: InvoiceContext) -> tuple[list[AmountReading], ...]:
    """Subtotal, VAT and total readings: the labels and the table rows of any page read. The sales
    total line of a sales invoice is the total when no other total label is read, else the
    subtotal."""
    pages = ctx.pages
    rows = row_readings(pages)
    subtotal = amount_readings(pages, lab.SUBTOTAL_LABELS, names.SUBTOTAL)
    vat = amount_readings(pages, lab.VAT_LABELS, names.VAT_TOTAL)
    total = amount_readings(pages, lab.TOTAL_LABELS, names.TOTAL) + rows[names.TOTAL]
    sales = sales_readings(pages)
    if total:
        subtotal += sales
    else:
        total += sales
    summary = summary_readings(pages)
    return (
        subtotal + rows[names.SUBTOTAL] + summary[names.SUBTOTAL],
        vat + rows[names.VAT_TOTAL] + summary[names.VAT_TOTAL],
        total + summary[names.TOTAL],
    )


def _bare_confirmed(
    item: AmountReading,
    subtotal: AmountReading | None,
    vat: AmountReading | None,
    words_item: Words | None,
) -> bool:
    """A bare "Tổng", "Cộng" or "Total" is a total only when subtotal + VAT = it or the words
    say the same amount."""
    by_sum = sum_check(_amount_of(subtotal), _amount_of(vat), item.amount) is True
    by_words = words_check(item.amount, words_item) is True
    return by_sum or by_words


def _bare_totals(
    ctx: InvoiceContext,
    subtotal: AmountReading | None,
    vat: AmountReading | None,
    words_item: Words | None,
) -> list[AmountReading]:
    """The bare total labels of any page read that the figures or the words confirm."""
    bare = amount_readings(ctx.pages, lab.BARE_TOTAL_LABELS, names.TOTAL)
    return [item for item in bare if _bare_confirmed(item, subtotal, vat, words_item)]


def read_totals(ctx: InvoiceContext, limit: float) -> list[ReadField]:
    """Subtotal, VAT, total, currency and amount in words, from any page read."""
    subtotal, vat_all, total = _amount_totals(ctx)
    sub_main = _main(subtotal)
    plain_vat = _main([item for item in vat_all if not item.rate])
    words = words_readings(ctx.pages, ctx.source)
    words_item = main_words(words)
    total = total + _bare_totals(ctx, sub_main, plain_vat, words_item)
    total_main = _main(total)
    vat = _vat_candidates(vat_all, sub_main, total_main)
    vat_main = _main(vat)
    sum_vote = sum_check(_amount_of(sub_main), _amount_of(vat_main), _amount_of(total_main))
    words_vote = words_check(_amount_of(total_main), words_item)
    words_code = words_item.code if words_item is not None else None
    readings: dict[str, list[Reading]] = {
        names.SUBTOTAL: _agreed(subtotal, sum_vote),
        names.VAT_TOTAL: _agreed(vat, sum_vote),
        names.TOTAL: _agreed(total, combine([sum_vote, words_vote])),
        names.AMOUNT_IN_WORDS: _agreed_words(words, words_vote),
        names.CURRENCY: currency_readings(
            currency_lines(ctx.pages), marker_readings(total), words_code
        ),
    }
    return _fields(readings, ctx, limit)


def _amount_of(item: AmountReading | None) -> Amount | None:
    return None if item is None else item.amount


def _agreed(items: Sequence[AmountReading], vote: bool | None) -> list[Reading]:
    return [with_agreement(item.reading, vote) for item in items]


def _agreed_words(items: Sequence[Words], vote: bool | None) -> list[Reading]:
    return [with_agreement(item.reading, vote) for item in items]


def _fields(
    readings: dict[str, list[Reading]], ctx: InvoiceContext, limit: float
) -> list[ReadField]:
    found = [read_field(name, readings[name], ctx.source, limit) for name in ORDER]
    return [item for item in found if item is not None]
