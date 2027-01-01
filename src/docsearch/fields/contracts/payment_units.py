"""Sentences of a payment article (M15-T47): where each sentence starts and ends, and what kind of
payment sentence each one is.

An article body is cut into pieces: a piece ends at ``.``, ``!`` or ``?`` followed by white space
or by the line end; ``;`` and ``:`` do not close it. A group is one or more pieces: it goes on
while the piece before is open, and a listed line goes on while the group has a label that ends
with ``:`` ("thành ba đợt:" and its lines).

Each group has one kind (``payment_kind``):

- none: it names no payment, or names a payment that is not a price of the contract (a deposit,
  a penalty, a unit price, a total, a return of goods, a consequence clause, a side cost);
- unsure: it names a payment with a time or a way, or a payer paying, but it is not an act of
  paying the price of this contract (see ``payment_act``): to check;
- sure: a label of payment, or an act of paying (a payer pays, or an impersonal form states the
  payment) with a time, a way or parts.

The kind is decided by the sentence's own words; no page context is read. Pure, no I/O.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Final

from docsearch.fields.contracts.context import PageFinds
from docsearch.fields.contracts.payment_act import is_sure_act
from docsearch.fields.finders.base import strip_span
from docsearch.fields.matching import fold

# A listed line: a bullet, or the parts of a number ("-", "2.", "4.1)").
LIST_MARK_RE: Final = re.compile(
    r"(?:(?P<bullet>[\-+*\u2022])|(?P<number>\d{1,2}(?:\.\d{1,2})*)[.)])\s+"
)
_PIECE_RE: Final = re.compile(r"(?:[.!?](?=\S)|[^.!?])+(?:[.!?]+|$)")


class PaymentKind(Enum):
    """What a sentence is for payment: no payment term, a payment to check, or a sure one."""

    NONE = "none"
    UNSURE = "unsure"
    SURE = "sure"


_PAYMENT_RE: Final = re.compile(
    r"thanh toan|duoc tra\b|tra (?:no|luong|tien|cuoc|du|goc|tung|dinh ky|theo|vao) "
    r"|dot (?:\d|mot |hai |ba |bon |nam |sau |tiep )"  # an instalment: "Đợt 1", "đợt một"
)
# Words that make a sentence no payment term: a deposit, a penalty, late interest, a unit price,
# a sum given as a total ("tổng thanh toán" is a value, see labels.VALUE_LABELS).
_NOT_PAYMENT_RE: Final = re.compile(
    r"dat coc|ky quy(?! dinh)|tien coc|(?<!hoa )\bdon gia\b|lai cham|lai qua han"
    r"|\bphat\b(?! hanh)|(?:gia tri|so tien|tong|tong so|tong tien) thanh toan"
    r"|tai khoan thanh toan"
    # a returned good or a refund, a paper of the payment, its currency
    r"|(?:hoan tra|tra lai (?:hang(?! (?:thang|quy|nam|ky|tuan))|san pham|tien))\b"
    r"|ho so thanh toan|dong tien thanh toan"
)
# A clause of consequence: "chậm thanh toán quá 30 ngày thì", "quá hạn thì", "nếu ... thì".
_CONSEQUENCE_RE: Final = re.compile(
    r"(?:cham|qua han|tre han|khong thanh toan|khong tra|neu)\b.*\bthi\b"
)
# A payment says when, how or in which parts: a share, a term of days, a day of the month, a
# condition of its time, a way of paying, an instalment. Without one a sentence is no payment term.
_WHEN_HOW_RE: Final = re.compile(
    r"\d{1,3}\s*%|trong vong|sau khi|truoc ngay|vao ngay|\bngay \d{1,2}\b|ke tu\b|cham nhat\b"
    r"|\bhang (?:thang|quy|nam)\b"
    r"|\bkhi (?:ky|nhan|nghiem thu|ban giao|giao|hoan thanh|hoan tat)\b"
    r"|\bbang (?:chuyen khoan|tien mat|sec|the|thu tin dung|hinh thuc)\b"
    r"|\btheo (?:tung|cac)\b|\b(?:dot|ky|lan) (?:\d|mot|hai|ba|bon|nam|sau|tiep)\b"
    r"|\bthanh (?:\w+ )?(?:dot|ky|lan)\b"
)
# A payment of a side cost (utilities, transport, bank fees, tax) is not the price of the contract.
_SIDE_COST_RE: Final = re.compile(
    r"thanh toan (?:(?:tien|chi phi|le phi|phi) )?(?:dien|nuoc|van chuyen|ngan hang"
    r"|chuyen tien|gia tri gia tang)\b|thanh toan thue\b"
)
_CLOSERS: Final = (".", "!", "?")


@dataclass(frozen=True, slots=True)
class _Piece:
    start: int
    end: int
    folded: str
    closed: bool
    listed: bool
    lead: bool  # ends with ":"


@dataclass(frozen=True, slots=True)
class Group:
    """Sentences of an article that go together: offsets in the page text, and what they say.

    Attributes:
        start, end: Offsets of the first and the last character, white space trimmed.
        closed: True when the last piece ends with ``.``, ``!`` or ``?``.
        payment: True when the group is a sure payment term (see ``payment_kind``).
        unsure: True when the group is a payment sentence to check.
    """

    start: int
    end: int
    closed: bool
    payment: bool
    unsure: bool


def payment_kind(folded: str, *, labelled: bool = False) -> PaymentKind:
    """What a folded sentence is for payment. A label of payment is sure whatever its words.
    Otherwise it is sure only when it says the payment itself (a payer pays, or an impersonal
    form of paying) and says when, how or in which parts; any other sentence with a payment word
    and a when or a how, or a payer paying without one, is to check. Consequence clauses and
    sentences that name no payment (a deposit, a penalty, a unit price) are left out."""
    if _NOT_PAYMENT_RE.search(folded) is not None:
        return PaymentKind.NONE
    if labelled:
        return PaymentKind.SURE
    clauses = [_unlisted(clause) for clause in _CLAUSE_SPLIT_RE.split(folded)]
    clauses = [clause for clause in clauses if clause and not _is_consequence(clause)]
    judged = " ".join(clauses)
    if not judged or _SIDE_COST_RE.search(judged) is not None:
        return PaymentKind.NONE
    sure_form = any(is_sure_act(clause) for clause in clauses)
    if not (sure_form or _PAYMENT_RE.search(judged) is not None):
        return PaymentKind.NONE
    when_how = _WHEN_HOW_RE.search(judged) is not None
    if sure_form and when_how:
        return PaymentKind.SURE
    return PaymentKind.UNSURE if sure_form or when_how else PaymentKind.NONE


def is_payment(folded: str, *, labelled: bool = False) -> bool:
    """True when a folded sentence is a sure payment term (see ``payment_kind``)."""
    return payment_kind(folded, labelled=labelled) is PaymentKind.SURE


_CLAUSE_SPLIT_RE: Final = re.compile(r"[.;]")
_LIST_START_RE: Final = re.compile(r"^(?:[\-+*\u2022]|[a-z]\)|\d{1,2}(?:\.\d{1,2})*[.)])\s+")


def _unlisted(clause: str) -> str:
    """The clause without the list mark that starts it, white space trimmed."""
    return _LIST_START_RE.sub("", clause.strip(), count=1).strip()


def _is_consequence(clause: str) -> bool:
    return _CONSEQUENCE_RE.search(clause) is not None


def _mark_end(text: str, lead: int, stop: int) -> int:
    """The offset after the list mark that starts ``text[lead:stop]`` (``lead`` when none): the
    dot of a number ("3.2.") does not end a piece."""
    match = LIST_MARK_RE.match(fold(text[lead:stop]))
    return lead if match is None else lead + match.end()


def _line_spans(text: str, line_start: int) -> list[tuple[int, int]]:
    """The pieces of one line as ``(start, end)`` offsets in the page text, white space trimmed."""
    lead, stop = strip_span(text, 0, len(text))
    if lead >= stop:
        return []
    spans: list[tuple[int, int]] = []
    matches = _PIECE_RE.finditer(text, _mark_end(text, lead, stop))
    for number, match in enumerate(matches):
        start = lead if number == 0 else match.start()
        begin, end = strip_span(text, start, match.end())
        if begin < end:
            spans.append((line_start + begin, line_start + end))
    return spans


def _pieces(pf: PageFinds, first: int, last: int) -> list[_Piece]:
    """The pieces of lines ``first`` to ``last`` (exclusive), in order, with absolute offsets."""
    found: list[_Piece] = []
    for line in pf.lines[first:last]:
        for start, end in _line_spans(line.text, line.start):
            text = pf.page.text[start:end]
            folded = fold(text)
            found.append(
                _Piece(
                    start=start,
                    end=end,
                    folded=folded,
                    closed=text.endswith(_CLOSERS),
                    listed=LIST_MARK_RE.match(folded) is not None,
                    lead=text.endswith(":"),
                )
            )
    return found


def _joins(group: list[_Piece], piece: _Piece) -> bool:
    """True when ``piece`` goes on the group before it: the piece before is open, or it is a
    listed line of a group with a label ending in ":"."""
    if not group[-1].closed:
        return True
    return piece.listed and any(item.lead for item in group)


def _group_of(pf: PageFinds, members: list[_Piece], *, labelled: bool) -> Group:
    start, end = members[0].start, members[-1].end
    kind = payment_kind(fold(pf.page.text[start:end]), labelled=labelled)
    return Group(
        start=start,
        end=end,
        closed=members[-1].closed,
        payment=kind is PaymentKind.SURE,
        unsure=kind is PaymentKind.UNSURE,
    )


def continuation_end(pf: PageFinds, last: int) -> int | None:
    """The end of the sentence that goes on from the page before: the pieces of lines ``0`` to
    ``last`` (exclusive) up to the first closed one, or None when no piece closes them."""
    for piece in _pieces(pf, 0, last):
        if piece.closed:
            return piece.end
    return None


def passage_groups(pf: PageFinds, first: int, last: int, *, labelled: bool = False) -> list[Group]:
    """The groups of the lines ``first`` to ``last`` (exclusive), in page order. ``labelled``: the
    first line carries a label of payment, which makes its group a payment term by itself."""
    groups: list[Group] = []
    members: list[_Piece] = []
    for piece in _pieces(pf, first, last):
        if members and not _joins(members, piece):
            groups.append(_group_of(pf, members, labelled=labelled and not groups))
            members = []
        members.append(piece)
    if members:
        groups.append(_group_of(pf, members, labelled=labelled and not groups))
    return groups
