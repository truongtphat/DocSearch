"""Font-family lists of the stylesheet (M14-T02). Plain Python: no Qt import at run time.

:func:`family_stack` builds a CSS ``font-family`` list. :func:`font_families` picks the heading,
body and mono lists: the bundled families when :class:`FontFamilies` is given, otherwise the single
``font_family`` of the tokens (the behaviour before M14-T02).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from docsearch.gui.theme.tokens import Tokens

if TYPE_CHECKING:
    from docsearch.gui.theme.fonts import FontFamilies


@dataclass(frozen=True)
class Families:
    """The three CSS ``font-family`` lists the stylesheet uses."""

    heading: str
    body: str
    mono: str


def family_stack(first: str, rest: tuple[str, ...] = ()) -> str:
    """``first`` then ``rest``: quoted, comma separated, empty and repeated names left out."""
    names: list[str] = []
    for name in (first, *rest):
        if name and name not in names:
            names.append(name)
    return ", ".join(f'"{name}"' for name in names)


def font_families(tokens: Tokens, fonts: FontFamilies | None = None) -> Families:
    """The heading, body and mono lists for ``tokens`` and the loaded ``fonts`` (if any)."""
    mono = family_stack(tokens.font_mono[0], tokens.font_mono[1:])
    if fonts is None:
        plain = family_stack(tokens.font_family)
        return Families(heading=plain, body=plain, mono=mono)
    return Families(
        heading=family_stack(fonts.ui, tokens.font_heading),
        body=family_stack(fonts.numbers, tokens.font_body),
        mono=mono,
    )
