"""Evaluation of the e-invoice reader against truth (M13-T13): files table and field scores.

``field_report`` takes (expectation, observation) pairs, one per file, and returns the files table
(group, expected outcome, outcome, reason code, count), the number of files whose outcome differs
from the expected one, and the per-field scores over every invoice that has a truth. A file
whose read failed contributes all its truth fields as misses, so a failure is never hidden.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from docsearch.accuracy.einvoice_fields import FieldScore, flatten, tally
from docsearch.accuracy.einvoice_flags import Pair
from docsearch.accuracy.einvoice_observe import Expectation, Observation


@dataclass(frozen=True, slots=True)
class FileRow:
    """Files that had the same group, expected outcome, outcome and reason code."""

    group: str
    expected: str
    outcome: str
    reason: str
    count: int


@dataclass(frozen=True, slots=True)
class FieldReport:
    """The files table, the outcome mismatches and the field scores of one run."""

    fields: tuple[FieldScore, ...]
    files: tuple[FileRow, ...]
    total: int
    mismatches: int


def _file_rows(pairs: Sequence[Pair]) -> tuple[FileRow, ...]:
    counts: Counter[tuple[str, str, str, str]] = Counter(
        (exp.group, exp.expected, obs.outcome, obs.reason) for exp, obs in pairs
    )
    return tuple(
        FileRow(group, expected, outcome, reason, count)
        for (group, expected, outcome, reason), count in sorted(counts.items())
    )


def _read_fields(observation: Observation) -> dict[str, str]:
    return {} if observation.invoice is None else flatten(observation.invoice)


def _truth_fields(expectation: Expectation) -> dict[str, str] | None:
    return None if expectation.truth is None else flatten(expectation.truth)


def field_report(pairs: Sequence[Pair]) -> FieldReport:
    """Score every file: the files table, the outcome mismatches and the per-field scores."""
    scored: list[tuple[dict[str, str], dict[str, str]]] = []
    for expectation, observation in pairs:
        truth = _truth_fields(expectation)
        if truth is not None:
            scored.append((_read_fields(observation), truth))
    mismatches = sum(1 for exp, obs in pairs if obs.outcome != exp.expected)
    return FieldReport(
        fields=tally(scored),
        files=_file_rows(pairs),
        total=len(pairs),
        mismatches=mismatches,
    )
