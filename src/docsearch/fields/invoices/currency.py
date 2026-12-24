"""The currency of an invoice (M15-T13): the currency line, else the marker printed at a total.

A currency line ("Loại tiền: VND") is confirmed by the markers printed at the totals and by the
words, when they name the same currency; a contradiction makes it check. Without a line, the marker
of the main total is labelled only when the words name the same currency. No currency printed gives
no value: a default is never read. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Sequence

from docsearch.domain import document_lists as names
from docsearch.fields.finders.currency import currency_code
from docsearch.fields.invoices import labels as lab
from docsearch.fields.invoices.amounts import AmountReading
from docsearch.fields.invoices.context import PageLayout, Reading, with_agreement
from docsearch.fields.invoices.lines import NAME_EDGE
from docsearch.fields.invoices.totals_votes import combine


def currency_lines(pages: Sequence[PageLayout]) -> list[Reading]:
    """The currency named by a currency line ("Loại tiền: VND")."""
    found: list[Reading] = []
    for page in pages:
        for item in page.occurrences(lab.CURRENCY_LABELS):
            if item.value is None:
                continue
            text = item.value.cell.text.strip(NAME_EDGE)
            code = currency_code(text, suffix=True, grouped=True)
            if code is not None:
                found.append(
                    Reading(
                        name=names.CURRENCY,
                        value=code,
                        raw=text,
                        page=page,
                        words=item.value.cell.words,
                    )
                )
    return found


def marker_readings(amounts: Sequence[AmountReading]) -> list[Reading]:
    """The currency marker printed at each total, as readings of the currency."""
    return [
        Reading(
            name=names.CURRENCY,
            value=item.amount.code,
            raw=item.amount.marker,
            page=item.reading.page,
            words=item.reading.words,
            labelled=False,
        )
        for item in amounts
        if item.amount.code is not None and item.amount.marker
    ]


def _main(readings: Sequence[Reading]) -> Reading | None:
    return min(readings, key=lambda item: item.top_left, default=None)


def _lines_readings(
    lines: list[Reading], markers: list[Reading], words_code: str | None
) -> list[Reading]:
    main = _main(lines)
    votes: list[bool | None] = []
    if main is not None:
        votes += [item.value == main.value for item in markers]
        votes += [None if words_code is None else words_code == main.value]
    return [with_agreement(item, combine(votes)) for item in lines]


def currency_readings(
    lines: list[Reading], markers: list[Reading], words_code: str | None
) -> list[Reading]:
    """The currency readings: the currency line judged by the markers and the words; else the
    marker of the main total, labelled only when the words name the same currency."""
    if lines:
        return _lines_readings(lines, markers, words_code)
    main_marker = _main(markers)
    if main_marker is None:
        return []
    agreed = None if words_code is None else words_code == main_marker.value
    return [dataclasses.replace(main_marker, labelled=agreed is True, agrees=agreed)]
