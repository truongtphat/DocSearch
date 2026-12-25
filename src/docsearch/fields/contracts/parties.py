"""Party fields of a contract (M15-T08): party role, party name and party tax code.

The parties are the finds of ``find_parties`` in page order; a party's index is its place in that
order and does not change. A tax code belongs to the party in whose block it stands: from the start
of the party to the start of the next party, and at most 15 lines below the party's start. A tax
code with no party is dropped. A role letter ("(Bên A)") is not part of the role. More than six
parties give the first two only, each with the doubt ``many_parties``. A name from the layout rule
(no role heading) stays ``check`` by its finder doubts. A doubt of the name alone (``name_cut``)
lowers the name only, never the role or the tax code (M15-T38). Pure, no I/O.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, replace
from typing import Final

from docsearch.domain.document_fields import ReadField
from docsearch.domain.document_lists import PARTY_NAME, PARTY_ROLE, PARTY_TAX_CODE
from docsearch.fields.certainty import judge, to_field
from docsearch.fields.contracts.context import ContractContext, PageFinds
from docsearch.fields.contracts.labels import ROLE_LETTER_SUFFIX
from docsearch.fields.finders import Found, PartyBlock
from docsearch.fields.finders.base import LAYOUT_NAME, make_found
from docsearch.fields.matching import fold
from docsearch.text.tax_code import parse_tax_code

MAX_PARTIES: Final = 6
KEPT_WHEN_MANY: Final = 2
MANY_PARTIES: Final = "many_parties"
TAX_CODE_LINES: Final = 15
_ROLE_LETTER_RE: Final = re.compile(ROLE_LETTER_SUFFIX, re.IGNORECASE)


@dataclass(frozen=True, slots=True)
class _Party:
    """A party with the page it stands on."""

    page: PageFinds
    block: PartyBlock


def _role_text(role: str) -> str:
    """The role without its letter: "Bên cung cấp dịch vụ (Bên A)" is "Bên cung cấp dịch vụ"."""
    return _ROLE_LETTER_RE.sub("", role).strip()


def _all_parties(ctx: ContractContext) -> list[_Party]:
    """The parties named before the first article, each once: the first mention wins.

    Party words in the articles and the signature block repeat the parties; they are no new ones.
    """
    kept: list[_Party] = []
    seen: set[str] = set()
    for pf in ctx.pages:
        for block in pf.parties:
            if pf.first_article is not None and block.span.start >= pf.first_article:
                break
            keys = {f"name {fold(block.name)}"}
            if block.role:
                keys.add(f"role {fold(block.role)}")
            if not keys & seen:
                kept.append(_Party(pf, block))
            seen |= keys
        if pf.first_article is not None:
            break
    return kept


def _limit(parties: list[_Party]) -> list[_Party]:
    """All parties, or the first two with a doubt when there are more than ``MAX_PARTIES``."""
    if len(parties) <= MAX_PARTIES:
        return parties
    return [
        _Party(item.page, replace(item.block, doubts=(*item.block.doubts, MANY_PARTIES)))
        for item in parties[:KEPT_WHEN_MANY]
    ]


def _role_found(item: _Party) -> Found | None:
    """The role as written, found inside the party's block; None when the block lacks it."""
    role = _role_text(item.block.role)
    if not role:
        return None
    start, end = item.block.span.start, item.block.span.end
    at = fold(item.page.page.text[start:end]).find(fold(role))
    if at < 0:
        return None
    begin = start + at
    return make_found(role, item.page.page, begin, begin + len(role), item.block.doubts)


def _name_found(item: _Party) -> Found:
    """The name's find: its span and the doubts of the party and of the name (M15-T38)."""
    span = item.block.name_span
    doubts = (*item.block.doubts, *item.block.name_doubts)
    return make_found(item.block.name, item.page.page, span.start, span.end, doubts)


def _read_role(ctx: ContractContext, item: _Party, index: int) -> ReadField | None:
    found = _role_found(item)
    if found is None:
        return None
    labelled = LAYOUT_NAME not in item.block.doubts
    level, reasons = judge(found, source=ctx.source, labelled=labelled)
    return to_field(PARTY_ROLE, found, level, reasons, index)


def _read_name(ctx: ContractContext, item: _Party, index: int) -> ReadField:
    found = _name_found(item)
    labelled = LAYOUT_NAME not in item.block.doubts
    level, reasons = judge(found, source=ctx.source, labelled=labelled)
    return to_field(PARTY_NAME, found, level, reasons, index)


def _owner(parties: Sequence[_Party], page: PageFinds, offset: int) -> int | None:
    """The position in ``parties`` of the party on ``page`` whose block holds ``offset``."""
    owner: int | None = None
    for position, item in enumerate(parties):
        if item.page is page and item.block.span.start <= offset:
            owner = position
    if owner is None:
        return None
    start = parties[owner].block.span.start
    within = page.page.text.count("\n", start, offset) <= TAX_CODE_LINES
    return owner if within else None


def _tax_owners(ctx: ContractContext, parties: Sequence[_Party]) -> dict[int, list[Found]]:
    """The tax codes of each party, keyed by the party's position in ``parties``."""
    owned: dict[int, list[Found]] = {}
    for page in ctx.pages:
        for tax in page.tax_codes:
            owner = _owner(parties, page, tax.span.start)
            if owner is not None:
                owned.setdefault(owner, []).append(tax)
    return owned


def _tax_agrees(found: Found) -> bool | None:
    """A second reading: the check digit is right (True) or wrong (False); None when it has none."""
    parsed = parse_tax_code(str(found.value))
    if parsed is None or parsed.check_ok is None:
        return None
    return parsed.check_ok


def _read_tax(
    ctx: ContractContext, taxes: Sequence[Found], index: int, extra: tuple[str, ...]
) -> ReadField:
    """The party's tax code: the first code of its block; other codes are rivals."""
    first = taxes[0]
    found = replace(first, doubts=(*first.doubts, *extra))
    level, reasons = judge(
        found,
        source=ctx.source,
        labelled=True,
        rivals=list(taxes[1:]),
        agrees=_tax_agrees(found),
    )
    return to_field(PARTY_TAX_CODE, found, level, reasons, index)


def read_parties(ctx: ContractContext) -> list[ReadField]:
    """The role, name and tax code of every party, by page order."""
    parties = _limit(_all_parties(ctx))
    owned = _tax_owners(ctx, parties)
    fields: list[ReadField] = []
    for index, item in enumerate(parties):
        role = _read_role(ctx, item, index)
        if role is not None:
            fields.append(role)
        fields.append(_read_name(ctx, item, index))
        if index in owned:
            extra = (MANY_PARTIES,) if MANY_PARTIES in item.block.doubts else ()
            fields.append(_read_tax(ctx, owned[index], index, extra))
    return fields
