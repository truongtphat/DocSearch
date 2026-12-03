"""Reference searchers for the accuracy harness (M0-T11).

``BaselineSearcher`` stands in for the real search service until M2. It scans the ground-truth
texts of set A directly (a perfect extractor), so the harness can be proven end to end before
any engine exists. A page matches when the folded query is a substring of the folded page, or
when both are equal after the normalisation the golden list asks for: number and date formats,
spaces and dashes in codes, and line-break hyphens. Without that normalisation a plain substring
search cannot find the alternative forms the golden list uses.

``LossySearcher`` wraps another searcher and drops every n-th result list. The harness must
report that as a recall failure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from docsearch.accuracy.golden import Location, QueryOptions
from docsearch.accuracy.runner import SearchFn, TextFn
from docsearch_testkit.golden_gen import fold
from docsearch_testkit.truth import iter_truth

_NUMERIC_DATE = re.compile(r"(?<!\d)(\d{2})([/.-])(\d{2})\2(\d{4})(?!\d)")
_WORD_DATE = re.compile(r"ngay (\d{2}) thang (\d{2}) nam (\d{4})")
_AMOUNT_SEPARATOR = re.compile(r"(?<=\d)[.,](?=\d{3}(?!\d))")
_SPACE_OR_DASH = re.compile(r"[\s-]")


def canonical(text: str) -> str:
    """Folded text with dates as ISO, amount separators and spaces or dashes removed."""
    dated = _WORD_DATE.sub(r"\3-\2-\1", _NUMERIC_DATE.sub(r"\4-\3-\1", fold(text)))
    return _SPACE_OR_DASH.sub("", _AMOUNT_SEPARATOR.sub("", dated))


@dataclass(frozen=True)
class _PageForms:
    """One page of set A: its location, folded text and canonical text (no page text kept)."""

    location: Location
    folded: str
    canonical: str


class BaselineSearcher:
    """Searches the truth texts of set A. Loads them once; every call is a pure function."""

    def __init__(self, set_a_dir: Path) -> None:
        self._pages = tuple(
            _PageForms(
                location=Location(file=truth.file, page=unit.number),
                folded=fold(unit.text),
                canonical=canonical(unit.text),
            )
            for _, truth in iter_truth(set_a_dir)
            for unit in truth.units
        )

    def __call__(self, query: str, options: QueryOptions) -> list[Location]:
        """Return every page that matches the query. Search options are not used by the baseline."""
        del options  # the baseline has no folder, type or fuzzy handling
        needle = fold(query)
        if not needle:
            return []
        key = canonical(query)
        return [
            page.location for page in self._pages if needle in page.folded or key in page.canonical
        ]


class LossySearcher:
    """Wraps a searcher and returns an empty list for every ``drop_every``-th call."""

    def __init__(self, inner: SearchFn, drop_every: int = 3) -> None:
        if drop_every < 1:
            raise ValueError("drop_every must be at least 1")
        self._inner = inner
        self._drop_every = drop_every
        self._calls = 0

    def __call__(self, query: str, options: QueryOptions) -> list[Location]:
        self._calls += 1
        results = list(self._inner(query, options))
        if self._calls % self._drop_every == 0:
            return []
        return results


def truth_text_fn(set_a_dir: Path) -> TextFn:
    """Return a text provider that answers with the ground-truth text (a perfect extractor)."""
    texts = {
        (truth.file, unit.number): unit.text
        for _, truth in iter_truth(set_a_dir)
        for unit in truth.units
    }

    def get_text(file: str, unit: int) -> str | None:
        return texts.get((file, unit))

    return get_text
