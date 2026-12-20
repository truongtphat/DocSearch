"""What a search looked for, and how each highlighted word matched (M14-T07).

``SearchExplanation`` lists the words of a query as the user typed them, in groups. ``MatchKind``
says whether a highlighted word is the typed word (EXACT) or matched only after folding accents
and case, through a finance token, or as an OCR-typo variant (NORMALIZED). Frozen data, no I/O.
Never log these values: they hold the user's query text.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class MatchKind(StrEnum):
    """How a highlighted word matched: the typed word itself, or only after normalising."""

    EXACT = "exact"
    NORMALIZED = "normalized"


@dataclass(frozen=True, slots=True)
class SearchExplanation:
    """The words of a search, grouped.

    Attributes:
        words: Words and phrases as typed (NFC, accents kept).
        unaccented: Their accent-less forms, only where they differ from ``words``.
        amounts: Words that are wholly an amount, as typed (e.g. ``1.500.000``).
        dates: Words that are wholly a date, as typed (e.g. ``15/03/2024``).
        codes: Words with separators that are one sequence (e.g. ``HĐ.01.XY1234567890``).
        ocr_variants: Words also searched with OCR-typo tolerance. Empty when the option is off.
    """

    words: tuple[str, ...] = ()
    unaccented: tuple[str, ...] = ()
    amounts: tuple[str, ...] = ()
    dates: tuple[str, ...] = ()
    codes: tuple[str, ...] = ()
    ocr_variants: tuple[str, ...] = ()

    @property
    def is_empty(self) -> bool:
        """True when every group is empty."""
        return not any(
            (self.words, self.unaccented, self.amounts, self.dates, self.codes, self.ocr_variants)
        )


def explanation_to_dict(explanation: SearchExplanation) -> dict[str, list[str]]:
    """The explanation as JSON-ready lists. All six keys, in this order, even when empty.

    The single serializer of CLI, MCP and GUI, so that their outputs agree.
    """
    return {
        "words": list(explanation.words),
        "unaccented": list(explanation.unaccented),
        "amounts": list(explanation.amounts),
        "dates": list(explanation.dates),
        "codes": list(explanation.codes),
        "ocr_variants": list(explanation.ocr_variants),
    }
