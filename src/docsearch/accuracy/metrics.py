"""Accuracy metrics: CER for text, search recall/precision/page accuracy, indexing completeness.

Pure functions only: no file I/O (M0-T09). Locations are compared on (file, page). A golden
location with ``page=None`` covers every page of its file (as in the golden example for the
"code" query); a ``must_not`` location with ``page=None`` matches every page of its file.
"""

from __future__ import annotations

import functools
import re
import unicodedata
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from rapidfuzz.distance import Levenshtein

from docsearch.accuracy.golden import GoldenQuery, Location
from docsearch.domain.search_spec import MatchType
from docsearch.text.languages import builtin_registry
from docsearch.text.normalize import Normalizer

_WHITESPACE = re.compile(r"\s+")


def normalize_ws(text: str) -> str:
    """NFC-normalise, collapse every whitespace run to one space and strip the ends."""
    return _WHITESPACE.sub(" ", unicodedata.normalize("NFC", text)).strip()


@functools.cache
def _accent_folder() -> Normalizer:
    """Accent folding from the shipped language packs (M2-T03). Immutable, built once."""
    return Normalizer(builtin_registry().enabled(("vi", "en")))


def cer(reference: str, hypothesis: str, *, ignore_accents: bool = False) -> float:
    """Character error rate: Levenshtein distance over the length of the reference.

    Accents count as errors unless ``ignore_accents`` is set. An empty reference scores 0.0
    when the hypothesis is also empty and 1.0 otherwise.
    """
    ref = normalize_ws(reference)
    hyp = normalize_ws(hypothesis)
    if ignore_accents:
        folder = _accent_folder()
        ref, hyp = folder.fold_accents(ref), folder.fold_accents(hyp)
    if not ref:
        return 0.0 if not hyp else 1.0
    return Levenshtein.distance(ref, hyp) / len(ref)


@dataclass(frozen=True)
class QueryScore:
    """Scores of one golden query against the locations a search returned."""

    query_id: str
    recall: float
    precision: float
    page_accuracy: float
    must_not_violations: int
    missed: tuple[Location, ...]


@dataclass(frozen=True)
class Aggregate:
    """Macro averages over several queries, plus the ids of the queries that failed."""

    count: int
    recall: float
    precision: float
    page_accuracy: float
    must_not_violations: int
    failed_ids: tuple[str, ...]


@dataclass(frozen=True)
class Completeness:
    """How many files are indexed, listed as failed, or silently skipped."""

    total: int
    indexed: int
    failed: int
    silent_skips: tuple[str, ...]

    @property
    def ratio(self) -> float:
        """Share of files that are either indexed or recorded as failed (1.0 if none)."""
        return 1.0 if self.total == 0 else (self.indexed + self.failed) / self.total


def _covers(expected: Location, returned: Location) -> bool:
    """True when ``returned`` is the expected location (or any page of it if page is None)."""
    if expected.file != returned.file:
        return False
    return expected.page is None or expected.page == returned.page


def _unique(locations: Iterable[Location]) -> tuple[Location, ...]:
    """Drop repeated locations, keeping the first occurrence of each."""
    return tuple(dict.fromkeys(locations))


def _matches(expected: Location, found: Sequence[Location]) -> bool:
    """True when some returned location satisfies the expected location."""
    return any(_covers(expected, r) for r in found)


def _covered_by(returned: Location, pool: Sequence[Location]) -> bool:
    """True when the returned location is satisfied by some location in ``pool``."""
    return any(_covers(p, returned) for p in pool)


def _recall(expected: Sequence[Location], found: Sequence[Location]) -> float:
    if not expected:
        return 1.0
    hits = sum(1 for e in expected if _matches(e, found))
    return hits / len(expected)


def _precision(expected: Sequence[Location], found: Sequence[Location]) -> float:
    if not found:
        return 1.0
    relevant = sum(1 for r in found if _covered_by(r, expected))
    return relevant / len(found)


def _page_accuracy(expected: Sequence[Location], found: Sequence[Location]) -> float:
    """Among expected pages whose file was returned, the share whose exact page was returned.

    Only expected locations with a page number count; a whole-file expectation has no page to
    get right. Returns 1.0 when nothing is applicable.
    """
    returned_files = {r.file for r in found}
    applicable = [e for e in expected if e.page is not None and e.file in returned_files]
    if not applicable:
        return 1.0
    found_set = frozenset(found)
    correct = sum(1 for e in applicable if e in found_set)
    return correct / len(applicable)


def score_query(q: GoldenQuery, returned: Sequence[Location]) -> QueryScore:
    """Score one query. Duplicated expected or returned locations count once."""
    expected = _unique(q.expect)
    found = _unique(returned)
    missed = tuple(e for e in expected if not _matches(e, found))
    violations = sum(1 for r in found if _covered_by(r, q.must_not))
    return QueryScore(
        query_id=q.id,
        recall=_recall(expected, found),
        precision=_precision(expected, found),
        page_accuracy=_page_accuracy(expected, found),
        must_not_violations=violations,
        missed=missed,
    )


def _mean(values: Sequence[float]) -> float:
    """Average of the values; 1.0 for an empty list (nothing to get wrong)."""
    return sum(values) / len(values) if values else 1.0


def aggregate(scores: Sequence[QueryScore]) -> Aggregate:
    """Macro averages. A query fails when recall is below 1 or it has a must_not violation."""
    failed = tuple(s.query_id for s in scores if s.recall < 1.0 or s.must_not_violations > 0)
    return Aggregate(
        count=len(scores),
        recall=_mean([s.recall for s in scores]),
        precision=_mean([s.precision for s in scores]),
        page_accuracy=_mean([s.page_accuracy for s in scores]),
        must_not_violations=sum(s.must_not_violations for s in scores),
        failed_ids=failed,
    )


def aggregate_by_tag(
    queries: Sequence[GoldenQuery], scores: Sequence[QueryScore]
) -> dict[str, Aggregate]:
    """Aggregate the scores of the queries carrying each tag. Every query needs a score."""
    groups = _group_scores(queries, scores, lambda q: sorted(q.tags))
    return {tag: aggregate(groups[tag]) for tag in sorted(groups)}


def aggregate_by_match(
    queries: Sequence[GoldenQuery], scores: Sequence[QueryScore]
) -> dict[str, Aggregate]:
    """Aggregate the scores by match type (M11-T09). Only the match types that occur get an
    entry; the entries follow the order of ``MatchType``. Every query needs a score."""
    order = {match.value: index for index, match in enumerate(MatchType)}
    groups = _group_scores(queries, scores, lambda q: [q.options.match.value])
    return {key: aggregate(groups[key]) for key in sorted(groups, key=order.__getitem__)}


def _group_scores(
    queries: Sequence[GoldenQuery],
    scores: Sequence[QueryScore],
    keys_of: Callable[[GoldenQuery], Iterable[str]],
) -> dict[str, list[QueryScore]]:
    """The scores grouped by each key of each query (a query may have several keys)."""
    by_id = {s.query_id: s for s in scores}
    groups: dict[str, list[QueryScore]] = {}
    for q in queries:
        score = by_id.get(q.id)
        if score is None:
            raise ValueError(f"no score for query id {q.id}")
        for key in keys_of(q):
            groups.setdefault(key, []).append(score)
    return groups


def completeness(all_files: Iterable[str], indexed: set[str], failed: set[str]) -> Completeness:
    """Classify each file as indexed, failed or silently skipped.

    Streams ``all_files`` (each path once). A file in ``indexed`` counts as indexed even if it
    is also in ``failed``. Only files in neither set are silent skips.
    """
    total = 0
    indexed_count = 0
    failed_count = 0
    silent: list[str] = []
    for path in all_files:
        total += 1
        if path in indexed:
            indexed_count += 1
        elif path in failed:
            failed_count += 1
        else:
            silent.append(path)
    return Completeness(
        total=total,
        indexed=indexed_count,
        failed=failed_count,
        silent_skips=tuple(silent),
    )
