"""CLI and app parity for every search option (M11-T08, D-080, D-084).

Set A is generated and indexed once. Its files get modified times spread over about two years
(file *i*, sorted by path, is ``i * 23`` days older than today), so each quick period selects a
different set of files. Each case is then run through ``docsearch search --json`` and through the
search view model, and the two must agree: the same refusal, or the same browse flag, total and
ordered rows. The helpers are shared with ``test_parity`` through ``parity_support``.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import MatchType, Period, SortOrder
from docsearch.services.search import SearchService
from docsearch_testkit.golden_gen import build_golden
from tests.gui.parity_support import (
    OptionCase,
    Reading,
    app_reading,
    cli_reading,
    index_set,
    use_index,
)

pytestmark = pytest.mark.gui

DAY_SPACING = 23  # file i (sorted by path) is i * 23 days older than today
NOON = time(12, 0)
MATCH_QUERIES = 6  # golden queries run with every match type
SORT_QUERIES = 4  # golden queries run with newest and oldest
PERIOD_QUERIES = 3  # golden queries run with every quick period
MIN_MATCH_TYPES_WITH_HITS = 3
MIN_PERIODS_NON_EMPTY = 5
MIN_WORDS_PERIODS_NON_EMPTY = 12  # of the 24 words+period cases (3 queries x 8 periods)
OLDER_FROM_DAYS = 400  # the hand-set range: from 400 days ago ...
OLDER_TO_DAYS = 90  # ... to 90 days ago


@dataclass(frozen=True, slots=True)
class OptionCases:
    """The cases of each group, built from the golden queries and today."""

    matches: tuple[OptionCase, ...]
    sorts: tuple[OptionCase, ...]
    periods: tuple[OptionCase, ...]
    browses: tuple[OptionCase, ...]
    dates: tuple[OptionCase, ...]
    defaults: tuple[OptionCase, ...]


@dataclass(frozen=True, slots=True)
class Compared:
    """One case with the CLI's reading and the app's reading of it."""

    case: OptionCase
    cli: Reading
    app: Reading

    @property
    def mismatch(self) -> bool:
        return self.cli != self.app or self.app.browse != self.case.browse


@dataclass(frozen=True, slots=True)
class Groups:
    """The compared cases of each group, in the order of :class:`OptionCases`."""

    matches: tuple[Compared, ...]
    sorts: tuple[Compared, ...]
    periods: tuple[Compared, ...]
    browses: tuple[Compared, ...]
    dates: tuple[Compared, ...]
    defaults: tuple[Compared, ...]


def spread_dates(root: Path, today: date) -> None:
    """Give each generated PDF under ``root`` a modified time at noon, ``i * 23`` days ago."""
    for index, path in enumerate(sorted(root.rglob("*.pdf"))):
        stamp = datetime.combine(today - timedelta(days=index * DAY_SPACING), NOON).timestamp()
        os.utime(path, (stamp, stamp))


def build_option_cases(
    queries: Sequence[GoldenQuery], today: date, period_queries: Sequence[GoldenQuery]
) -> OptionCases:
    """The option cases: every match type, newest and oldest, every period, browses, dates."""
    ordered = sorted(queries, key=lambda query: query.id)
    matches = tuple(
        OptionCase(f"{query.id}-match-{match.value}", query.query, match=match)
        for query in ordered[:MATCH_QUERIES]
        for match in MatchType
    )
    sorts = tuple(
        OptionCase(f"{query.id}-sort-{sort.value}", query.query, sort=sort)
        for query in ordered[:SORT_QUERIES]
        for sort in (SortOrder.NEWEST, SortOrder.OLDEST)
    )
    periods = tuple(
        OptionCase(f"{query.id}-period-{period.value}", query.query, period=period)
        for query in period_queries
        for period in Period
    )
    browses = [OptionCase(f"browse-{p.value}", "", period=p, browse=True) for p in Period]
    browses.append(OptionCase("browse-type-pdf", "", kind=FileKind.PDF, browse=True))
    browses += [
        OptionCase(f"browse-oldest-{p.value}", "", period=p, sort=SortOrder.OLDEST, browse=True)
        for p in Period
    ]
    dates = _hand_set_cases(ordered[0].query, today)
    defaults = tuple(
        OptionCase(f"{query.id}-default", query.query, default_match=True)
        for query in ordered
        if len(query.query.split()) >= 2
    )[:MATCH_QUERIES]
    return OptionCases(matches, sorts, periods, tuple(browses), dates, defaults)


def _hand_set_cases(text: str, today: date) -> tuple[OptionCase, ...]:
    days = (today - timedelta(days=OLDER_FROM_DAYS), today - timedelta(days=OLDER_TO_DAYS))
    return (
        OptionCase("dates-words", text, dates=days),
        OptionCase("dates-browse", "", dates=days, browse=True),
    )


def most_hits(
    queries: Sequence[GoldenQuery], service: SearchService, today: date
) -> tuple[GoldenQuery, ...]:
    """The PERIOD_QUERIES golden queries with the most hits without a period (ties by id)."""
    totals = [
        (_total(app_reading(service, OptionCase(q.id, q.query), today)), q.id, q) for q in queries
    ]
    totals.sort(key=lambda row: (-row[0], row[1]))
    return tuple(query for _, _, query in totals[:PERIOD_QUERIES])


def _compare(
    cases: Sequence[OptionCase], runner: CliRunner, service: SearchService, today: date
) -> tuple[Compared, ...]:
    return tuple(
        Compared(case, cli_reading(runner, case), app_reading(service, case, today))
        for case in cases
    )


@pytest.fixture(scope="module")
def groups(tmp_path_factory: pytest.TempPathFactory) -> Groups:
    """Set A indexed with its dates spread, then every option case read both ways once."""
    today = date.today()
    indexed = index_set(
        tmp_path_factory.mktemp("parity_options"),
        prepare=lambda root: spread_dates(root, today),
    )
    queries = sorted(build_golden(indexed.root), key=lambda query: query.id)
    runner = CliRunner()
    with pytest.MonkeyPatch.context() as patch:
        use_index(indexed, patch)
        service = SearchService(Settings())
        cases = build_option_cases(queries, today, most_hits(queries, service, today))
        result = Groups(
            matches=_compare(cases.matches, runner, service, today),
            sorts=_compare(cases.sorts, runner, service, today),
            periods=_compare(cases.periods, runner, service, today),
            browses=_compare(cases.browses, runner, service, today),
            dates=_compare(cases.dates, runner, service, today),
            defaults=_compare(cases.defaults, runner, service, today),
        )
    if date.today() != today:
        pytest.skip("the date changed during the run; periods may resolve on different days")
    return result


def _mismatches(rows: Sequence[Compared]) -> list[str]:
    return [row.case.case_id for row in rows if row.mismatch]


def _total(reading: Reading) -> int:
    return reading.outcome.total if reading.outcome is not None else 0


def _pairs(reading: Reading) -> tuple[tuple[str, int], ...]:
    return () if reading.outcome is None else reading.outcome.pairs


def test_every_match_type_gives_the_same_hits_in_cli_and_app(groups: Groups) -> None:
    assert groups.matches
    mismatches = _mismatches(groups.matches)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.matches)} match cases differ"


def test_newest_and_oldest_give_the_same_order_in_cli_and_app(groups: Groups) -> None:
    assert groups.sorts
    mismatches = _mismatches(groups.sorts)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.sorts)} sort cases differ"


def test_every_period_gives_the_same_hits_in_cli_and_app(groups: Groups) -> None:
    assert groups.periods
    mismatches = _mismatches(groups.periods)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.periods)} period cases differ"


def test_browse_gives_the_same_files_in_cli_and_app(groups: Groups) -> None:
    """Browses by period, by type and by period with oldest first."""
    assert groups.browses
    mismatches = _mismatches(groups.browses)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.browses)} browse cases differ"


def test_hand_set_dates_give_the_same_results_in_cli_and_app(groups: Groups) -> None:
    assert len(groups.dates) == 2
    mismatches = _mismatches(groups.dates)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.dates)} date cases differ"


def test_the_default_search_gives_the_same_hits_in_cli_and_app(groups: Groups) -> None:
    """No --match and no match set in the app: the exact phrase (D-093) in both."""
    assert groups.defaults
    mismatches = _mismatches(groups.defaults)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.defaults)} default cases differ"
    assert any(_total(row.app) > 0 for row in groups.defaults)


def test_the_option_cases_are_not_trivially_empty(groups: Groups) -> None:
    """Guards: hits on both sides for several match types, several non-empty periods, and
    newest and oldest ordering differently for at least one search."""
    types_with_hits = {
        row.case.match for row in groups.matches if _total(row.cli) > 0 and _total(row.app) > 0
    }
    assert len(types_with_hits) >= MIN_MATCH_TYPES_WITH_HITS, (
        f"only {len(types_with_hits)} match types have hits on both sides"
    )
    plain_periods = [
        row
        for row in groups.browses
        if row.case.period is not None
        and row.case.sort is SortOrder.RELEVANCE
        and row.case.kind is None
    ]
    non_empty = [row for row in plain_periods if _total(row.app) > 0]
    assert len(non_empty) >= MIN_PERIODS_NON_EMPTY, (
        f"only {len(non_empty)} of {len(plain_periods)} periods select files"
    )
    words_with_period = [
        row for row in groups.periods if _total(row.cli) > 0 and _total(row.app) > 0
    ]
    assert len(words_with_period) >= MIN_WORDS_PERIODS_NON_EMPTY, (
        f"only {len(words_with_period)} of {len(groups.periods)} words+period cases have hits"
    )
    newest_by_query = {
        row.case.case_id.removesuffix("-sort-newest"): row
        for row in groups.sorts
        if row.case.case_id.endswith("-sort-newest")
    }
    reordered = [
        row.case.case_id
        for row in groups.sorts
        if row.case.case_id.endswith("-sort-oldest")
        and _pairs(row.app)
        != _pairs(newest_by_query[row.case.case_id.removesuffix("-sort-oldest")].app)
    ]
    assert reordered, "newest and oldest give the same order for every search"
