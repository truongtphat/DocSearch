"""List marks of payment lines (M15-T08, M15-T47): bullets and numbers that tie a line to a label.

A mark is a bullet, or the parts of a number ("4.1" is ``(4, 1)``). The passage of a payment label
goes on over the lines that belong to it: its own list, a part of its number, the first line of a
new list. Pure, no I/O.
"""

from __future__ import annotations

import re
from typing import Final

from docsearch.fields.contracts.payment_units import LIST_MARK_RE

type Mark = str | tuple[int, ...]  # a bullet, or the parts of a number

# The number of a label line may stand without its full stop: "4 Thanh toán:".
LABEL_NUMBER_RE: Final = re.compile(r"(?P<number>\d{1,2}(?:\.\d{1,2})*)\s+")


def mark_of(folded: str) -> Mark | None:
    """The mark of a listed line: the bullet, or the parts of the number; None for other lines."""
    match = LIST_MARK_RE.match(folded)
    if match is None:
        return None
    return match["bullet"] or parts(match["number"])


def label_mark(folded: str) -> Mark | None:
    """The mark of a label line: its number, when it has one, else its list mark."""
    bare = LABEL_NUMBER_RE.match(folded)
    return mark_of(folded) if bare is None else parts(bare["number"])


def parts(number: str) -> tuple[int, ...]:
    return tuple(int(part) for part in number.split("."))


def next_mark(mark: Mark) -> Mark:
    """The mark of the next line of the same list: "4.1" gives "4.2"; a bullet stays."""
    return mark if isinstance(mark, str) else (*mark[:-1], mark[-1] + 1)


def belongs(own: Mark | None, previous: Mark | None, mark: Mark) -> bool:
    """True when a listed line is part of the passage of a label whose own mark is ``own``.

    The line after the label in the label's own list ("5." after "4. Thanh toán:") is another
    matter. A part of the label's number ("4.1."), the first line of a new list and the line after
    ``previous`` belong to it.
    """
    if own is not None and mark == next_mark(own):
        return False
    if isinstance(mark, str):
        return True
    if isinstance(own, tuple) and len(mark) > len(own) and mark[: len(own)] == own:
        return True
    return mark[-1] == 1 or (previous is not None and mark == next_mark(previous))
