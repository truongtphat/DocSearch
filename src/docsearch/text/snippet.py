"""Snippets and highlight spans for search hits (M2-T10).

The text shown is always the NFC original (with accents). Highlights are found in the search
form of the same page, which the normalizer keeps one character per character (D-004, D-024),
so every span index refers to the same position in the original. Matching is by whole word:
a word of the query matches a word of the page, never a part of one.

Pure functions, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable
from dataclasses import dataclass

from docsearch.text.normalize import to_nfc

SNIPPET_WIDTH = 160
# Characters kept before the first highlight, so the match is near the start of the snippet.
LEAD_CHARS = 40
_WORD = re.compile(r"[^\W_]+")


@dataclass(frozen=True, slots=True)
class Snippet:
    """Text to show and the highlighted spans in it.

    ``highlights`` are ``(start, end)`` offsets into ``text``; each satisfies
    ``0 <= start < end <= len(text)``. Empty when nothing could be highlighted.
    """

    text: str
    highlights: tuple[tuple[int, int], ...]


def query_words(terms: Iterable[str]) -> frozenset[str]:
    """The words of the search terms, as they appear in the search form.

    A phrase gives each of its words. Finance tokens are not words of the query and are not
    passed in, so a token-only match gets no highlight.
    """
    return frozenset(match.group(0) for term in terms for match in _WORD.finditer(term))


def find_spans(search_text: str, words: Collection[str]) -> list[tuple[int, int]]:
    """Spans of whole words of ``search_text`` that are in ``words``, in text order."""
    return [
        (match.start(), match.end())
        for match in _WORD.finditer(search_text)
        if match.group(0) in words
    ]


def _single_line(text: str) -> str:
    """Replace each whitespace character by a space. One for one, so offsets are kept."""
    return "".join(" " if ch.isspace() else ch for ch in text)


def _last_space(text: str, begin: int, end: int) -> int:
    """Index of the last whitespace in ``text[begin:end]``, or -1."""
    for index in range(end - 1, begin - 1, -1):
        if text[index].isspace():
            return index
    return -1


def _first_space(text: str, begin: int, end: int) -> int:
    """Index of the first whitespace in ``text[begin:end]``, or -1."""
    for index in range(begin, end):
        if text[index].isspace():
            return index
    return -1


def _window(text: str, spans: list[tuple[int, int]], width: int) -> tuple[int, int]:
    """Start and end of the snippet window, cut at whitespace where possible."""
    if not spans:
        return 0, min(len(text), width)
    first_start, first_end = spans[0]
    start = max(0, first_start - LEAD_CHARS)
    if start > 0:
        cut = _first_space(text, start, first_start)
        if cut != -1:
            start = cut + 1
    end = min(len(text), start + width)
    if end < len(text):
        cut = _last_space(text, first_end, end)
        if cut != -1:
            end = cut
    return start, end


def build_snippet(
    original: str,
    search_text: str,
    words: Collection[str],
    *,
    width: int = SNIPPET_WIDTH,
) -> Snippet:
    """Snippet of ``original`` around the first match of ``words``, with all its matches marked.

    ``search_text`` is the search form of the page. If the lengths differ (the offsets cannot be
    trusted), no highlight is given and the snippet is the start of the text.
    """
    text = to_nfc(original)
    if len(text) != len(search_text):
        return Snippet(text=_single_line(text[:width]), highlights=())
    spans = find_spans(search_text, words)
    start, end = _window(text, spans, width)
    highlights = tuple(
        (span_start - start, span_end - start)
        for span_start, span_end in spans
        if span_start >= start and span_end <= end
    )
    return Snippet(text=_single_line(text[start:end]), highlights=highlights)
