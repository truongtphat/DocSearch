"""Typo-tolerant matching for ``--fuzzy`` search (M3-T10). Pure functions, no I/O.

Two steps. The index only proposes candidates: pages whose ``pages_tri`` trigrams include one
of the trigrams of the query word, or of one of its one-letter variants when the word has up to
seven letters (a typo can remove every trigram of a short word, so the variants are needed). This
module then verifies each candidate with a Levenshtein distance: a plain query word is satisfied
by a page word of at least ``MIN_FUZZY_LENGTH`` letters that is within ``max_edits`` of it (one
edit for 4-7 letters, two for 8 or more). Phrases and words under four letters are exact only.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Sequence

from rapidfuzz import process
from rapidfuzz.distance import Levenshtein

from docsearch.domain.models import FuzzyCandidate, FuzzyTerm

TRIGRAM_LENGTH = 3
MIN_FUZZY_LENGTH = 4
ONE_EDIT_MAX_LENGTH = 7
ALPHABET = "abcdefghijklmnopqrstuvwxyz"
_WORD = re.compile(r"[^\W_]+")


def is_fuzzy_word(word: str) -> bool:
    """True when a word is long enough to be matched with typos."""
    return len(word) >= MIN_FUZZY_LENGTH


def max_edits(word: str) -> int:
    """Most Levenshtein edits that still count as the same word: 1 for 4-7 letters, else 2."""
    if not is_fuzzy_word(word):
        return 0
    return 1 if len(word) <= ONE_EDIT_MAX_LENGTH else 2


def trigrams(text: str) -> tuple[str, ...]:
    """Distinct trigrams of ``text`` in order of first appearance; empty for a short text."""
    if len(text) < TRIGRAM_LENGTH:
        return ()
    grams = (text[i : i + TRIGRAM_LENGTH] for i in range(len(text) - TRIGRAM_LENGTH + 1))
    return tuple(dict.fromkeys(grams))


def one_edit_variants(word: str) -> Iterator[str]:
    """Every word one substitution, deletion or insertion of a letter away from ``word``."""
    for index in range(len(word)):
        yield word[:index] + word[index + 1 :]
        for letter in ALPHABET:
            yield word[:index] + letter + word[index + 1 :]
    for index in range(len(word) + 1):
        for letter in ALPHABET:
            yield word[:index] + letter + word[index:]


def candidate_grams(word: str) -> tuple[str, ...]:
    """Trigrams that find candidate pages for ``word`` (empty for a word under four letters)."""
    if not is_fuzzy_word(word):
        return ()
    grams = dict.fromkeys(trigrams(word))
    if len(word) <= ONE_EDIT_MAX_LENGTH:
        for variant in one_edit_variants(word):
            grams.update(dict.fromkeys(trigrams(variant)))
    return tuple(grams)


def shared_count(text: str, grams: Sequence[str]) -> int:
    """How many of ``grams`` occur in ``text``."""
    return sum(1 for gram in grams if gram in text)


def page_words(text_search: str) -> list[str]:
    """Distinct words of a page's search form, sorted (a stable order for ties)."""
    return sorted(set(_WORD.findall(text_search)))


def nearest(word: str, words: Sequence[str]) -> tuple[str, int] | None:
    """The page word closest to ``word`` and its edit distance, when within ``max_edits``."""
    limit = max_edits(word)
    pool = [candidate for candidate in words if len(candidate) >= MIN_FUZZY_LENGTH]
    if limit == 0 or not pool:
        return None
    choice = process.extractOne(word, pool, scorer=Levenshtein.distance, score_cutoff=limit)
    if choice is None:
        return None
    return str(choice[0]), int(choice[1])


def page_edits(text_search: str, terms: Sequence[FuzzyTerm], exact: Sequence[bool]) -> int | None:
    """Total edit distance of a page for all terms, or None when a term is not satisfied.

    A term the page matches exactly costs nothing. Otherwise the page must hold a word within
    ``max_edits`` of the term's word; phrases and short words have no such word.
    """
    words = page_words(text_search)
    total = 0
    for term, is_exact in zip(terms, exact, strict=True):
        if is_exact:
            continue
        found = nearest(term.word, words) if term.word else None
        if found is None:
            return None
        total += found[1]
    return total


def rank_fuzzy(candidates: Iterable[FuzzyCandidate], terms: Sequence[FuzzyTerm]) -> list[int]:
    """Page ids of the fuzzy tier, best first: fewest edits, most shared trigrams of the first
    fuzzy word, then page id. Pages that fail verification are left out."""
    driver = next((term.word for term in terms if term.word), "")
    grams = trigrams(driver)
    keyed: list[tuple[int, int, int]] = []
    for candidate in candidates:
        edits = page_edits(candidate.text_search, terms, candidate.exact)
        if edits is None:
            continue
        shared = shared_count(candidate.text_search, grams)
        keyed.append((edits, -shared, candidate.page_id))
    keyed.sort()
    return [page_id for _, _, page_id in keyed]


def best_page_words(page_search: str, words: Iterable[str]) -> frozenset[str]:
    """For each query word, the page word that satisfies it (the one within the edit limit).

    Words under four letters are skipped: they are exact and already highlighted by the caller.
    """
    page = page_words(page_search)
    chosen: set[str] = set()
    for word in words:
        found = nearest(word, page) if is_fuzzy_word(word) else None
        if found is not None:
            chosen.add(found[0])
    return frozenset(chosen)
