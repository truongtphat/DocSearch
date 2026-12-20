"""One search hit: a unit of one file with its highlighted snippet (M2-T10, M14-T07 split).

Moved out of ``domain/models.py`` so that the module stays small. ``models.py`` re-exports
``SearchHit``, so existing imports keep working. Frozen data, validated in ``__post_init__``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.search_explain import MatchKind


@dataclass(frozen=True, slots=True)
class SearchHit:
    """One search result: a unit of one file with a highlighted snippet.

    Attributes:
        file_path: Path of the matching file.
        kind: File kind of the matching file.
        unit_label: "page", "section" or "sheet".
        unit_number: 1-based number of the matching unit.
        snippet: Original text of the snippet, with accents.
        highlights: ``(start, end)`` offsets into ``snippet``; each must satisfy
            ``0 <= start < end <= len(snippet)``.
        source: Whether the matching text came from the text layer or OCR.
        ocr_confidence: Mean OCR confidence in 0..1, or ``None`` for text-layer hits.
        score: Ranking score; higher is better.
        needs_ocr: True when the file is still waiting for OCR, so the text may be incomplete
            (the GUI shows "Not fully read yet", M5-T03).
        file_mtime_ns: Modified time of the file in nanoseconds, as ``files.mtime_ns`` (M11-T06).
            0 when not read from the index.
        file_id: Index id of the file (M12-T02); 0 when not read from the index.
        highlight_kinds: How each highlight matched, parallel to ``highlights`` (M14-T07).
            Empty when not computed; otherwise the same length as ``highlights``.
    """

    file_path: Path
    kind: FileKind
    unit_label: str
    unit_number: int
    snippet: str
    highlights: tuple[tuple[int, int], ...]
    source: TextSource
    ocr_confidence: float | None
    score: float
    needs_ocr: bool = False
    file_mtime_ns: int = 0
    file_id: int = 0
    highlight_kinds: tuple[MatchKind, ...] = ()

    def __post_init__(self) -> None:
        if self.highlight_kinds and len(self.highlight_kinds) != len(self.highlights):
            raise ValueError("highlight_kinds must be parallel to highlights")
        for start, end in self.highlights:
            if not 0 <= start < end <= len(self.snippet):
                raise ValueError(
                    f"highlight ({start}, {end}) is outside snippet of length {len(self.snippet)}"
                )
