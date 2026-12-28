"""The block of one party (M15-T05, M15-T41): its record and the builder of the record.

``PartyBlock`` is re-exported by ``parties``, which finds the parties of a page; the block
records here are the same for every layout that gives a party.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.domain.document_fields import TextSpan
from docsearch.fields.base import PageText
from docsearch.fields.finders.base import strip_span
from docsearch.fields.finders.party_lines import Name


@dataclass(frozen=True, slots=True)
class PartyBlock:
    """One party of the page.

    Attributes:
        role: The role as written, e.g. "Bên A" or "Người lao động"; "" when none was found.
        name: The name, with line breaks replaced by single spaces.
        page: 1-based page number.
        span: Offsets of the party's lines in the page text (role or name line to the last line).
        raw: The lines of the block exactly as written: ``page.text[span.start:span.end]``.
        name_span: Offsets of the name in the page text; the text there equals the name apart
            from line breaks, and from a comma, semicolon or slash between two joined lines.
        doubts: Lower snake case codes saying why the party may be wrong; empty when none.
        name_doubts: Doubts of the name only (such as ``name_cut``); they lower the name, not the
            role or the tax code.
    """

    role: str
    name: str
    page: int
    span: TextSpan
    raw: str
    name_span: TextSpan
    doubts: tuple[str, ...] = ()
    name_doubts: tuple[str, ...] = ()


def party_block(
    page: PageText,
    role: str,
    name: Name,
    doubts: tuple[str, ...] = (),
    *,
    start: int | None = None,
    end: int | None = None,
) -> PartyBlock:
    """The block of a party: its span runs from ``start`` (default: the name) to ``end``."""
    begin = name.start if start is None else start
    first, stop = strip_span(page.text, begin, name.end if end is None else end)
    return PartyBlock(
        role=role,
        name=name.text,
        page=page.number,
        span=TextSpan(first, stop),
        raw=page.text[first:stop],
        name_span=TextSpan(name.start, name.end),
        doubts=doubts,
        name_doubts=name.doubts,
    )
