"""Join words that a line break split with a hyphen: ``thanh to-`` + ``án`` -> ``thanh toán``.

Only a hyphen at the end of a line, preceded by a letter, and a next line that starts with a
lower-case letter counts. A real hyphen at a line end (``2023-`` + ``12``) is kept. Pure
functions, stdlib only. Never log the text that is passed in.
"""

from __future__ import annotations

from collections.abc import Sequence

_HYPHEN = "-"


def join_hyphenated_lines(lines: Sequence[str]) -> list[str]:
    """Return ``lines`` with every line-break hyphen removed and the two halves joined.

    A chain (``a-``, ``b-``, ``c``) joins into one line. Lines that do not qualify are
    returned unchanged, in order.
    """
    joined: list[str] = []
    for line in lines:
        if joined and _continues_word(joined[-1], line):
            joined[-1] = joined[-1][:-1] + line
        else:
            joined.append(line)
    return joined


def _continues_word(previous: str, following: str) -> bool:
    """True when ``previous`` ends with ``letter-`` and ``following`` starts lower-case."""
    if len(previous) < 2 or not previous.endswith(_HYPHEN):
        return False
    return previous[-2].isalpha() and following[:1].islower()
