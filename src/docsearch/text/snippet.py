"""Snippets and highlight spans for search hits (M2-T10).

The text shown is always the NFC original (with accents). Highlights are found in the search
form of the same page, which the normalizer keeps one character per character (D-004, D-024),
so every span index refers to the same position in the original. Matching is by whole word:
a word of the query matches a word of the page, never a part of one.

Pure functions, no I/O. Never log the text passed in.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Sequence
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


def split_terms(terms: Iterable[str]) -> tuple[frozenset[str], frozenset[tuple[str, ...]]]:
    """Split search terms into single words and word sequences.

    A term of one word (``thue``) is a plain word. A term of several words (a phrase such as
    ``hop dong``, or a code such as ``hd.01.xy1234567890``) is a sequence: it is marked only
    where all its words follow each other, never as separate words (D-061).
    """
    words: set[str] = set()
    sequences: set[tuple[str, ...]] = set()
    for term in terms:
        parts = tuple(match.group(0) for match in _WORD.finditer(term))
        if len(parts) == 1:
            words.add(parts[0])
        elif parts:
            sequences.add(parts)
    return frozenset(words), frozenset(sequences)


def split_words(search_text: str) -> list[str]:
    """The whole words of a text in its search form, in order."""
    return [match.group(0) for match in _WORD.finditer(search_text)]


def words_with_prefix(search_text: str, prefixes: Collection[str]) -> frozenset[str]:
    """Whole words of ``search_text`` that start with one of ``prefixes`` (M11-T01).

    Empty prefixes are ignored. A prefix with a space or punctuation starts no single word,
    so it marks nothing here.
    """
    usable = tuple(prefix for prefix in prefixes if prefix)
    return frozenset(
        word for word in split_words(search_text) if any(word.startswith(p) for p in usable)
    )


def words_containing(search_text: str, parts: Collection[str]) -> frozenset[str]:
    """Whole words of ``search_text`` that contain one of ``parts`` (single-word parts only).

    A part with a space is a sequence, not a word: it is not handled here (the caller marks
    it through ``sequences`` when its words match whole). Empty parts are ignored.
    """
    usable = tuple(part for part in parts if part and not any(ch.isspace() for ch in part))
    return frozenset(
        word for word in split_words(search_text) if any(part in word for part in usable)
    )


def marked_indexes(
    tokens: Sequence[str],
    words: Collection[str],
    sequences: Collection[tuple[str, ...]] = (),
) -> set[int]:
    """Indexes of ``tokens`` to mark: each word in ``words`` and each run equal to a sequence."""
    marked = {index for index, token in enumerate(tokens) if token in words}
    for sequence in sequences:
        size = len(sequence)
        for index in range(len(tokens) - size + 1):
            if tuple(tokens[index : index + size]) == sequence:
                marked.update(range(index, index + size))
    return marked


def find_spans(
    search_text: str,
    words: Collection[str],
    sequences: Collection[tuple[str, ...]] = (),
) -> list[tuple[int, int]]:
    """Spans of ``search_text`` to mark, in text order.

    Each whole word in ``words`` is a span. Each run of consecutive words equal to a sequence is
    one span from its first word to its last (the separators between them are inside it).
    """
    found = list(_WORD.finditer(search_text))
    texts = [match.group(0) for match in found]
    spans = {(m.start(), m.end()) for m in found if m.group(0) in words}
    for sequence in sequences:
        size = len(sequence)
        for index in range(len(texts) - size + 1):
            if tuple(texts[index : index + size]) == sequence:
                spans.add((found[index].start(), found[index + size - 1].end()))
    return sorted(spans)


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
    sequences: Collection[tuple[str, ...]] = (),
    width: int = SNIPPET_WIDTH,
) -> Snippet:
    """Snippet of ``original`` around the first match of ``words``, with all its matches marked.

    ``search_text`` is the search form of the page. If the lengths differ (the offsets cannot be
    trusted), no highlight is given and the snippet is the start of the text.
    """
    text = to_nfc(original)
    if len(text) != len(search_text):
        return Snippet(text=_single_line(text[:width]), highlights=())
    spans = find_spans(search_text, words, sequences)
    start, end = _window(text, spans, width)
    highlights = tuple(
        (span_start - start, span_end - start)
        for span_start, span_end in spans
        if span_start >= start and span_end <= end
    )
    return Snippet(text=_single_line(text[start:end]), highlights=highlights)
