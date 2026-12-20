"""What the preview of one unit returns (M5-T04, split out of ``preview.py`` in M8-T14).

``preview.py`` re-exports ``PagePreview``, so existing imports keep working. Never log the text.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.domain.preview import Highlight
from docsearch.domain.search_explain import MatchKind


@dataclass(frozen=True, slots=True)
class PagePreview:
    """What the preview window shows for one unit.

    Attributes:
        image_png: Page image (PNG), or ``None`` for a text unit.
        text: The unit's text (NFC, with accents) for a text unit, else ``None``.
        highlights: Matched words on the page image, as page fractions. Empty for text units.
        match_count: Number of matches on this unit (highlights, or text spans for text units).
        unit_count: Number of units (pages, sections) in the file.
        text_spans: ``(start, end)`` offsets of the matches in ``text``. Empty for page images.
        layout_page: For a Word file shown in its original layout: the page of the layout PDF
            that is shown (1-based). ``None`` otherwise.
        layout_page_count: Number of pages of that layout PDF, or ``None``.
        layout_note: True when a Word file could not be laid out and its text is shown instead.
        highlight_kinds: How each highlight matched, parallel to ``highlights`` (M14-T07).
        span_kinds: How each text span matched, parallel to ``text_spans`` (M14-T07).
    """

    image_png: bytes | None
    text: str | None
    highlights: tuple[Highlight, ...]
    match_count: int
    unit_count: int
    text_spans: tuple[tuple[int, int], ...] = ()
    layout_page: int | None = None
    layout_page_count: int | None = None
    layout_note: bool = False
    highlight_kinds: tuple[MatchKind, ...] = ()
    span_kinds: tuple[MatchKind, ...] = ()
