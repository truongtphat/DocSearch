"""Accuracy runner: evaluates a search function and a text provider, then gives verdicts (M0-T10).

The search engine and the text store are passed in as callables, so the runner works before
the real engine exists. The runner reads no files and keeps no text: a text run holds numbers
and unit addresses only. A search that raises for one query is recorded as recall 0 for that
query, with the error message, and the run goes on.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.accuracy.metrics import (
    Aggregate,
    Completeness,
    QueryScore,
    aggregate,
    aggregate_by_match,
    aggregate_by_tag,
    cer,
    score_query,
)

SearchFn = Callable[[str, QueryOptions], Sequence[Location]]
TextFn = Callable[[str, int], str | None]
TextKind = Literal["text", "ocr_good", "ocr_poor"]
WORST_COUNT = 10


@dataclass(frozen=True)
class Targets:
    """Requirement targets (requirements/DocSearch.md, "Targets"). Defaults are the targets."""

    text_cer_max: float = 0.0
    ocr_cer_good_max: float = 0.02
    ocr_cer_poor_max: float = 0.08
    recall_text_min: float = 1.0
    recall_scan_fuzzy_min: float = 0.95
    page_accuracy_min: float = 1.0
    silent_skips_max: int = 0


@dataclass(frozen=True)
class QueryError:
    """A search call that raised. ``message`` is the exception type name only (no text)."""

    query_id: str
    message: str


@dataclass(frozen=True)
class SearchRun:
    """Scores of every golden query, aggregates, the query texts and any engine errors."""

    scores: tuple[QueryScore, ...]
    overall: Aggregate
    by_tag: dict[str, Aggregate]
    seconds: float
    errors: tuple[QueryError, ...] = ()
    query_texts: dict[str, str] = field(default_factory=dict)
    by_match: dict[str, Aggregate] = field(default_factory=dict)


@dataclass(frozen=True)
class UnitCer:
    """CER of one text unit (a page or a part of a file) against its ground truth."""

    file: str
    unit: int
    cer: float
    cer_no_accents: float
    missing: bool


@dataclass(frozen=True)
class TextRun:
    """CER of every unit, the means, the number of missing units and the worst units."""

    units: tuple[UnitCer, ...]
    mean_cer: float
    mean_cer_no_accents: float
    missing: int
    worst: tuple[UnitCer, ...]


@dataclass(frozen=True)
class Verdict:
    """One measure compared with its target. ``target`` is a readable text such as ">= 95%"."""

    name: str
    value: float
    target: str
    passed: bool


def run_search(queries: Sequence[GoldenQuery], search: SearchFn) -> SearchRun:
    """Run every query through ``search`` and score the returned locations."""
    started = time.perf_counter()
    scores: list[QueryScore] = []
    errors: list[QueryError] = []
    for query in queries:
        score, error = _run_one(query, search)
        scores.append(score)
        if error is not None:
            errors.append(QueryError(query_id=query.id, message=error))
    return SearchRun(
        scores=tuple(scores),
        overall=aggregate(scores),
        by_tag=aggregate_by_tag(queries, scores),
        seconds=time.perf_counter() - started,
        errors=tuple(errors),
        query_texts={query.id: query.query for query in queries},
        by_match=aggregate_by_match(queries, scores),
    )


def _run_one(query: GoldenQuery, search: SearchFn) -> tuple[QueryScore, str | None]:
    """Score one query. An engine exception becomes recall 0 plus its type name, not a crash."""
    try:
        returned = search(query.query, query.options)
    except Exception as exc:  # engine errors must not stop the run; they are recorded below
        return _failed_score(query), type(exc).__name__
    return score_query(query, returned), None


def _failed_score(query: GoldenQuery) -> QueryScore:
    return QueryScore(
        query_id=query.id,
        recall=0.0,
        precision=0.0,
        page_accuracy=0.0,
        must_not_violations=0,
        missed=query.expect,
    )


def run_text(truth: Iterable[tuple[str, int, str]], get_text: TextFn) -> TextRun:
    """Compare the stored text of each unit with its truth. Missing text scores CER 1.0."""
    units = tuple(
        _score_unit(file, unit, expected, get_text(file, unit)) for file, unit, expected in truth
    )
    worst = tuple(sorted(units, key=lambda u: (-u.cer, u.file, u.unit))[:WORST_COUNT])
    return TextRun(
        units=units,
        mean_cer=_average([u.cer for u in units]),
        mean_cer_no_accents=_average([u.cer_no_accents for u in units]),
        missing=sum(1 for u in units if u.missing),
        worst=worst,
    )


def _score_unit(file: str, unit: int, expected: str, actual: str | None) -> UnitCer:
    if actual is None:
        return UnitCer(file=file, unit=unit, cer=1.0, cer_no_accents=1.0, missing=True)
    return UnitCer(
        file=file,
        unit=unit,
        cer=cer(expected, actual),
        cer_no_accents=cer(expected, actual, ignore_accents=True),
        missing=False,
    )


def _average(values: Sequence[float]) -> float:
    """Mean of the values; 0.0 for no values (no text, no error)."""
    return sum(values) / len(values) if values else 0.0


def evaluate(
    search: SearchRun | None,
    text: TextRun | None,
    completeness: Completeness | None,
    targets: Targets,
    *,
    text_kind: TextKind = "text",
    recall_min: float | None = None,
) -> list[Verdict]:
    """Compare each measure that was run with its target. Absent measures give no verdict."""
    verdicts: list[Verdict] = []
    if search is not None:
        verdicts.extend(_search_verdicts(search, targets, text_kind, recall_min))
    if text is not None:
        verdicts.append(_text_verdict(text, targets, text_kind))
    if completeness is not None:
        verdicts.append(_completeness_verdict(completeness, targets))
    return verdicts


def _search_verdicts(
    search: SearchRun, targets: Targets, text_kind: TextKind, recall_min: float | None
) -> list[Verdict]:
    floor = recall_min if recall_min is not None else _default_recall(targets, text_kind)
    overall = search.overall
    return [
        Verdict("Recall", overall.recall, f">= {floor:.0%}", overall.recall >= floor),
        Verdict(
            "Page accuracy",
            overall.page_accuracy,
            f">= {targets.page_accuracy_min:.0%}",
            overall.page_accuracy >= targets.page_accuracy_min,
        ),
        Verdict(
            "Must-not violations",
            float(overall.must_not_violations),
            "= 0",
            overall.must_not_violations == 0,
        ),
    ]


def _default_recall(targets: Targets, text_kind: TextKind) -> float:
    return targets.recall_text_min if text_kind == "text" else targets.recall_scan_fuzzy_min


def _text_verdict(text: TextRun, targets: Targets, text_kind: TextKind) -> Verdict:
    limit = _text_limit(targets, text_kind)
    return Verdict(
        f"Text CER ({text_kind})",
        text.mean_cer,
        f"<= {limit:.1%}",
        text.mean_cer <= limit,
    )


def _text_limit(targets: Targets, text_kind: TextKind) -> float:
    if text_kind == "text":
        return targets.text_cer_max
    if text_kind == "ocr_good":
        return targets.ocr_cer_good_max
    return targets.ocr_cer_poor_max


def _completeness_verdict(completeness: Completeness, targets: Targets) -> Verdict:
    skips = len(completeness.silent_skips)
    return Verdict(
        "Silent skips",
        float(skips),
        f"<= {targets.silent_skips_max}",
        skips <= targets.silent_skips_max,
    )
