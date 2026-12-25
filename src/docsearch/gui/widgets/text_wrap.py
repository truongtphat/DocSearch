"""Break points for long words in wrapping labels (M15-T36, fix round 1).

A file name or a copy's path can be one word without a space; a label cannot wrap it, so it asks
for more width than its pane and the pane scrolls sideways. :func:`breakable` puts a zero-width
break point inside such a word. The text shown reads the same; only where a line may break changes.
"""

from __future__ import annotations

from typing import Final

ZERO_WIDTH_SPACE: Final = "\u200b"
BREAK_EVERY: Final = 20  # characters of a long word between two break points
COPY_BREAK_EVERY: Final = 40  # the same for a copy's path: a longer step keeps it readable


def breakable(text: str, *, every: int = BREAK_EVERY) -> str:
    """``text`` with a break point after every ``every`` characters of each word."""
    return " ".join(_cut(word, every) for word in text.split(" "))


def _cut(word: str, every: int) -> str:
    chunks = [word[start : start + every] for start in range(0, len(word), every)]
    return ZERO_WIDTH_SPACE.join(chunks)
