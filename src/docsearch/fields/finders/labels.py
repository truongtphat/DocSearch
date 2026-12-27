"""Label finder (M15-T05): the passage that follows a label such as "Ngày ký:" or "MST".

A label matches with the ``contains_words`` tolerance and must end at ":", ".", a space, a tab
or the line end. Where two labels match the same place, the longer label wins and gives the only
hit. The value is the text after the label on the same line, or the next non-blank line when
nothing follows the label. Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from docsearch.domain.document_fields import TextSpan
from docsearch.fields.base import PageText
from docsearch.fields.finders.base import Line, page_lines_at, strip_span
from docsearch.fields.matching import phrase_hits

_LABEL_END: str = ":. \t"
_VALUE_START: str = " \t:."
_BREAKS: str = ":;,."


@dataclass(frozen=True, slots=True)
class LabelHit:
    """A label and the passage that follows it.

    Attributes:
        label: The label as the caller wrote it.
        span: Offsets of the value in the page text: never empty, whitespace trimmed.
        on_next_line: True when the value is the next line, because nothing followed the label.
    """

    label: str
    span: TextSpan
    on_next_line: bool


@dataclass(frozen=True, slots=True)
class LabelPlace:
    """A label found in a text: where it is and which line (or cell, for the layout) holds it.

    Attributes:
        label: The label as the caller wrote it.
        start, end: Offsets of the label itself in the searched text.
        index: Index of the line (or of the cell in ``fields/layout``) that holds the label.
    """

    label: str
    start: int
    end: int
    index: int


def ends_cleanly(line: Line, rel_end: int) -> bool:
    """True when the label ends at the line end, or just before ":", ".", or a space."""
    return rel_end == len(line.text) or line.text[rel_end] in _LABEL_END


def is_run(text: str) -> bool:
    """True when a label's words stand together: no colon or stop between them ("Số: HD" is not
    the label "Số HĐ" followed by a value)."""
    return not any(ch in _BREAKS for ch in text)


def _candidates(lines: Sequence[Line], labels: Sequence[str]) -> list[LabelPlace]:
    found: list[LabelPlace] = []
    for index, line in enumerate(lines):
        for label, rel_start, rel_end in phrase_hits(line.text, labels):
            if ends_cleanly(line, rel_end) and is_run(line.text[rel_start:rel_end]):
                start = line.start + rel_start
                found.append(LabelPlace(label, start, line.start + rel_end, index))
    return found


def one_per_place(candidates: list[LabelPlace]) -> list[LabelPlace]:
    """Longest label first; a candidate that overlaps a kept one is dropped."""
    kept: list[LabelPlace] = []
    taken: set[int] = set()
    for cand in sorted(candidates, key=lambda c: (-len(c.label), c.start)):
        places = range(cand.start, cand.end)
        if taken.isdisjoint(places):
            taken.update(places)
            kept.append(cand)
    return sorted(kept, key=lambda c: c.start)


def _hit(page: PageText, lines: Sequence[Line], cand: LabelPlace) -> LabelHit | None:
    """The value after the label on its line, else on the next non-blank line."""
    line = lines[cand.index]
    start, end = strip_span(page.text, _value_start(page.text, cand.end, line.end), line.end)
    if start < end:
        return LabelHit(cand.label, TextSpan(start, end), on_next_line=False)
    return _next_line_hit(page, lines, cand)


def _value_start(text: str, start: int, end: int) -> int:
    """First offset from ``start`` that is not a label separator (white space, ":")."""
    pos = start
    while pos < end and text[pos] in _VALUE_START:
        pos += 1
    return pos


def _next_line_hit(page: PageText, lines: Sequence[Line], cand: LabelPlace) -> LabelHit | None:
    if cand.index + 1 >= len(lines):
        return None
    nxt = lines[cand.index + 1]
    start, end = strip_span(page.text, nxt.start, nxt.end)
    if start >= end:
        return None
    return LabelHit(cand.label, TextSpan(start, end), on_next_line=True)


def after_label(page: PageText, labels: Sequence[str]) -> Iterator[LabelHit]:
    """The passage after each label of ``labels`` in the page, in page order."""
    lines = page_lines_at(page)
    for cand in one_per_place(_candidates(lines, labels)):
        hit = _hit(page, lines, cand)
        if hit is not None:
            yield hit
