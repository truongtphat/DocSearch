"""Totals under column headings (M15-T30): a summary block after the item table.

Two shapes give the subtotal, VAT and total without a label on each line:

- a heading row with the subtotal, VAT and total headings ("Tiền hàng | Tiền thuế GTGT |
  Thanh toán") and the amounts on the line below it;
- a summary by rate: a heading row ("Thuế suất | Tiền trước thuế | Tiền thuế | Tổng tiền"), the
  rate lines (skipped), and a "Cộng" row with the amounts.

Each amount must stand under its own heading: as many amounts as headings, each one inside the
span of its heading (a tolerance of one word height). The heading row must lie below the top of the
item table, so the table's own columns ("Thành tiền", "Tiền thuế") are never totals. With three
amounts the sum is checked by ``totals``; with two (no total column) the readings carry the doubt
``column_unconfirmed``, so they are check. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.domain.preview import WordBox
from docsearch.fields.invoices.amounts import Amount, AmountReading, amount_tokens
from docsearch.fields.invoices.context import PageLayout, Reading, cell_raw, line_text
from docsearch.fields.invoices.lines import is_rate_text
from docsearch.fields.layout import LayoutLine, line_unit
from docsearch.fields.matching import fold

COLUMN_UNCONFIRMED: Final = "column_unconfirmed"  # two amounts, no total column to check them
CONG: Final = "cong"
_SUBTOTAL_HEADS: Final[tuple[str, ...]] = (
    "Thành tiền trước thuế",
    "Tiền trước thuế",
    "Tiền hàng",
    "Tiền chưa thuế",
    "Thành tiền",
)
_VAT_HEADS: Final[tuple[str, ...]] = ("Tiền thuế GTGT", "Tiền thuế")
_TOTAL_HEADS: Final[tuple[str, ...]] = ("Tiền thanh toán", "Thanh toán", "Tổng tiền")
_KINDS: Final[tuple[tuple[str, tuple[str, ...]], ...]] = (
    (names.SUBTOTAL, _SUBTOTAL_HEADS),
    (names.VAT_TOTAL, _VAT_HEADS),
    (names.TOTAL, _TOTAL_HEADS),
)
# The heads, longest first, so that "Tiền thuế" inside "Tiền thuế GTGT" is not read twice.
_HEADS: Final[tuple[tuple[str, tuple[str, ...]], ...]] = tuple(
    sorted(
        ((kind, tuple(fold(head).split())) for kind, heads in _KINDS for head in heads),
        key=lambda item: -len(item[1]),
    )
)


@dataclass(frozen=True, slots=True)
class _Head:
    """A heading of the summary row: its kind and the horizontal span of its words."""

    kind: str
    x0: float
    x1: float

    @property
    def centre(self) -> float:
        return (self.x0 + self.x1) / 2


def _folded_words(words: Sequence[WordBox]) -> list[str]:
    return [fold(word.text).strip(":.,()") for word in words]


def _heads_of(line: LayoutLine) -> list[_Head] | None:
    """The headings of a line, or None when it is no summary heading row: each kind at most once,
    a VAT heading and a subtotal or total heading. Words are used once, longest heading first."""
    words = list(line.words)
    tokens = _folded_words(words)
    used = [False] * len(words)
    found: list[_Head] = []
    for kind, parts in _HEADS:
        size = len(parts)
        for start in range(len(words) - size + 1):
            if any(used[start : start + size]) or tuple(tokens[start : start + size]) != parts:
                continue
            used[start : start + size] = [True] * size
            span = words[start : start + size]
            found.append(_Head(kind, min(w.x0 for w in span), max(w.x1 for w in span)))
    kinds = [head.kind for head in found]
    if len(set(kinds)) != len(kinds) or names.VAT_TOTAL not in kinds:
        return None
    if names.SUBTOTAL not in kinds and names.TOTAL not in kinds:
        return None
    return sorted(found, key=lambda head: head.centre)


def _value_line(lines: Sequence[LayoutLine], start: int) -> tuple[LayoutLine, bool] | None:
    """The first line from ``start`` that is no rate line, and whether it begins with "Cộng"."""
    for line in lines[start:]:
        if is_rate_text(line_text(line)):
            continue
        folded = _folded_words(line.words)
        if folded and folded[0] == CONG:
            return line, True
        return line, False
    return None


def _amounts_of(line: LayoutLine, skip: int) -> list[tuple[tuple[WordBox, ...], Amount]] | None:
    """The amounts of the words after ``skip`` words of the line, when they cover all of them."""
    words = line.words[skip:]
    found = list(amount_tokens(words, line_unit(line)))
    covered = sum(len(taken) for taken, _amount in found)
    if covered != len(words) or not found:
        return None
    return found


def _under(head: _Head, words: Sequence[WordBox], unit: float) -> bool:
    """True when the amount's words lie inside the heading's span (one word height of tolerance)."""
    centre = (min(w.x0 for w in words) + max(w.x1 for w in words)) / 2
    return head.x0 - unit <= centre <= head.x1 + unit


def _take_head(
    heads: list[_Head], used: set[str], words: Sequence[WordBox], unit: float
) -> _Head | None:
    """The unused heading that spans the amount's words, nearest to their centre; None when none."""
    centre = (min(w.x0 for w in words) + max(w.x1 for w in words)) / 2
    spanning = [h for h in heads if h.kind not in used and _under(h, words, unit)]
    return min(spanning, key=lambda h: abs(h.centre - centre), default=None)


def _readings(
    page: PageLayout,
    heads: list[_Head],
    line: LayoutLine,
    found: list[tuple[tuple[WordBox, ...], Amount]],
) -> dict[str, list[AmountReading]]:
    """One reading per amount, each under its own heading; nothing when they do not match. Two
    amounts may stand under two of three headings (no total column): they are check."""
    out: dict[str, list[AmountReading]] = {}
    if len(found) not in (2, len(heads)):
        return out
    unit = line_unit(line)
    doubts = (COLUMN_UNCONFIRMED,) if len(found) == 2 else ()
    used: set[str] = set()
    for words, amount in found:
        head = _take_head(heads, used, words, unit)
        if head is None:
            return {}
        used.add(head.kind)
        reading = Reading(
            name=head.kind,
            value=amount.value,
            raw=cell_raw(words),
            page=page,
            words=words,
            labelled=True,
            doubts=amount.doubts + doubts,
        )
        out.setdefault(head.kind, []).append(AmountReading(reading, amount, rate=False))
    return out


def _page_summary(page: PageLayout) -> dict[str, list[AmountReading]]:
    """The summary readings of one page: the first heading row below the item table that gives
    them, with its amounts (see the module text)."""
    lines = page.lines
    for index, line in enumerate(lines):
        if page.table_top is not None and min(w.y0 for w in line.words) <= page.table_top:
            continue
        heads = _heads_of(line)
        if heads is None:
            continue
        value = _value_line(lines, index + 1)
        if value is None:
            return {}
        found_line, begins_with_cong = value
        skip = 1 if begins_with_cong else 0
        found = _amounts_of(found_line, skip)
        if found is None:
            return {}
        return _readings(page, heads, found_line, found)
    return {}


def summary_readings(pages: Sequence[PageLayout]) -> dict[str, list[AmountReading]]:
    """Subtotal, VAT and total readings from the summary blocks of any page read."""
    out: dict[str, list[AmountReading]] = {
        names.SUBTOTAL: [],
        names.VAT_TOTAL: [],
        names.TOTAL: [],
    }
    for page in pages:
        for kind, items in _page_summary(page).items():
            out[kind] += items
    return out
