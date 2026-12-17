"""Flag table of the e-invoice checks (M13-T13): expected against raised, per rule.

Only invoices (expected outcome ``invoice``) carry flags. For every rule code: how many files
expect it, how many raised it, how many missed it (expected, not raised) and how many raised it
without being expected (a false alarm). A file is exact when its raised codes equal its expected
codes. The gate is zero missed and zero false alarms.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from docsearch.accuracy.einvoice_observe import OUTCOME_INVOICE, Expectation, Observation

Pair = tuple[Expectation, Observation]


@dataclass(frozen=True, slots=True)
class FlagRow:
    """One rule code over all checked invoices."""

    code: str
    expected: int
    raised: int
    missed: int
    false_alarms: int


@dataclass(frozen=True, slots=True)
class FlagReport:
    """The flag table and the number of invoices checked and exact."""

    rows: tuple[FlagRow, ...]
    checked: int
    exact: int


def _flag_row(code: str, pairs: Sequence[Pair]) -> FlagRow:
    expected = raised = missed = false_alarms = 0
    for expectation, observation in pairs:
        wanted = code in expectation.flags
        got = code in observation.flags
        expected += wanted
        raised += got
        missed += wanted and not got
        false_alarms += got and not wanted
    return FlagRow(code, expected, raised, missed, false_alarms)


def flag_report(pairs: Iterable[Pair], codes: Sequence[str]) -> FlagReport:
    """The table for ``codes`` (every registered rule, even when no file raised it)."""
    checked = [pair for pair in pairs if pair[0].expected == OUTCOME_INVOICE]
    rows = tuple(_flag_row(code, checked) for code in codes)
    exact = sum(
        1
        for expectation, observation in checked
        if set(expectation.flags) == set(observation.flags)
    )
    return FlagReport(rows=rows, checked=len(checked), exact=exact)
