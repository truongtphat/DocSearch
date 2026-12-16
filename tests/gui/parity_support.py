"""Shared helpers of the CLI and app parity suites (M5-T10, M11-T08).

Set A is generated in a temporary folder and indexed once with the real ``index`` command. The
CLI and the view model both read that index through the app-data folder (``DOCSEARCH_DATA_DIR``).
``cli_outcome`` and ``view_model_outcome`` read one search each way as the ordered
``(file, page)`` pairs of the first hits and the total.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery
from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.domain.search_spec import MatchType, Period, SortOrder
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.result_model import ResultModel
from docsearch.gui.viewmodels.search_loading import ERROR_QUERY
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.search.query import SearchMode
from docsearch.services.search import SearchService
from docsearch.services.status import default_index_exists
from docsearch_testkit.pdf_gen import generate_set_a
from tests.gui.search_fakes import FakeStatusSource, english_catalog

ENV_CONFIG = "DOCSEARCH_CONFIG"
SET_DOCUMENTS = 30  # the same set A size as tests/accuracy/test_golden_text.py
COMPARED_HITS = 100

Pair = tuple[str, int]


@dataclass(frozen=True, slots=True)
class ParityCase:
    """One search as both interfaces receive it. ``folder`` is relative to the set root."""

    case_id: str
    text: str
    mode: SearchMode
    kind: FileKind | None
    folder: str | None


@dataclass(frozen=True, slots=True)
class Outcome:
    """The total number of hits and the ordered ``(file, page)`` pairs of the first hits."""

    total: int
    pairs: tuple[Pair, ...]


@dataclass(frozen=True, slots=True)
class Reading:
    """One side's answer. ``outcome`` is ``None`` when the search was refused (exit 2 in the CLI,
    ``error.query`` in the app). ``browse`` tells whether the search listed files by its filters."""

    outcome: Outcome | None
    browse: bool = False


@dataclass(frozen=True, slots=True)
class World:
    """The generated set, its index folder and the cases compared on it."""

    root: Path
    data_dir: Path
    cases: tuple[ParityCase, ...]


def pair(path: str | Path, unit_number: int) -> Pair:
    """A hit as the comparison sees it: the file path as ``Path`` text, and the unit number."""
    return (str(Path(path)), unit_number)


def index_set(base: Path, prepare: Callable[[Path], None] | None = None) -> World:
    """Generate set A under ``base``, let ``prepare`` change its files, then index it with the CLI.

    ``prepare`` runs after generation and before indexing, so it can set modified times. The
    returned world has no cases; the caller adds them.
    """
    root = base / "set_a"
    data_dir = base / "app-data"
    generate_set_a(root, count=SET_DOCUMENTS)
    if prepare is not None:
        prepare(root)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        indexed = CliRunner().invoke(app, ["--json", "index", str(root)])
    assert indexed.exit_code == ExitCode.OK
    return World(root=root, data_dir=data_dir, cases=())


def use_index(indexed: World, monkeypatch: pytest.MonkeyPatch) -> World:
    """Point the app-data folder at the module's index for one test."""
    monkeypatch.setenv(ENV_DATA_DIR, str(indexed.data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    return indexed


def cli_args(root: Path, case: ParityCase, *, grouped: bool = False) -> list[str]:
    """The ``search --json`` arguments of a golden-style case, without ``--page``."""
    args = ["--json", "search", "--group" if grouped else "--no-group", case.text]
    if case.mode is SearchMode.EXACT:
        args.append("--exact")
    if case.mode is SearchMode.FUZZY:
        args.append("--fuzzy")
    if case.kind is not None:
        args += ["--type", case.kind.value]
    if case.folder is not None:
        args += ["--folder", str(root / case.folder)]
    return args


def read_cli(runner: CliRunner, args: Sequence[str], *, grouped: bool, label: str) -> Reading:
    """Run ``args`` page by page (the CLI page size) until the first rows are read.

    Ungrouped, the rows are hits: ``(file, page)``. Grouped, the rows are files: ``(file, best
    page)``. A browse lists files: ``(file, 1)``. ``total`` is the number of files for a grouped
    search and for a browse, and the number of hits otherwise.
    """
    pairs: list[Pair] = []
    total = 0
    browse = False
    page = 1
    while True:
        result = runner.invoke(app, [*args, "--page", str(page)])
        # D-083 says a refused option exits 2 with no JSON; nothing is parsed then.
        if result.exit_code == ExitCode.USAGE:
            return Reading(outcome=None)
        payload = json.loads(result.stdout)
        browse = bool(payload.get("browse", False))
        files_shaped = grouped or browse
        rows = payload["files"] if files_shaped else payload["hits"]
        total = int(payload["total_files"] if files_shaped else payload["total"])
        # D-083: a search with nothing found exits 5; the JSON is still complete.
        expected = ExitCode.NO_RESULTS if total == 0 else ExitCode.OK
        assert result.exit_code == expected, label
        for item in rows:
            pairs.append(pair(item["path"], _unit_of(item, grouped=grouped, browse=browse)))
        if not rows or len(pairs) >= min(total, COMPARED_HITS):
            break
        page += 1
    return Reading(outcome=Outcome(total=total, pairs=tuple(pairs[:COMPARED_HITS])), browse=browse)


def _unit_of(item: dict[str, Any], *, grouped: bool, browse: bool) -> int:
    if browse:
        return 1
    return int(item["best_unit"] if grouped else item["unit_number"])


def cli_outcome(
    runner: CliRunner, root: Path, case: ParityCase, *, grouped: bool = False
) -> Outcome:
    """The CLI outcome of a golden-style case (it must not be refused)."""
    reading = read_cli(
        runner, cli_args(root, case, grouped=grouped), grouped=grouped, label=case.case_id
    )
    assert reading.outcome is not None, case.case_id
    return reading.outcome


def hit_at(results: ResultModel[SearchHit], row: int) -> SearchHit:
    """The hit on ``row``. A page that is not loaded yet is loaded by the (synchronous) runner
    during the first call, so the second call returns it."""
    hit = results.hit_at(row)
    if hit is None:
        hit = results.hit_at(row)
    assert hit is not None
    return hit


def best_at(files: ResultModel[FileGroup], row: int) -> SearchHit:
    """The best hit of the file on ``row`` (a grouped list row); loads the page if needed."""
    group = files.hit_at(row)
    if group is None:
        group = files.hit_at(row)
    assert group is not None
    return group.best


def make_model(
    service: SearchService,
    *,
    grouped: bool = False,
    today: Callable[[], date] = date.today,
) -> SearchViewModel:
    """A search view model over ``service`` that runs its searches at once."""
    return SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=default_index_exists,
        catalog=english_catalog(),
        runner=run_now,
        grouped=grouped,
        today=today,
    )


def read_model(model: SearchViewModel, *, grouped: bool) -> Outcome:
    """The outcome the model shows: its total and the first rows of its result list."""
    rows = min(model.total, COMPARED_HITS)
    if grouped:
        best = (best_at(model.files, row) for row in range(rows))
        return Outcome(
            total=model.total, pairs=tuple(pair(hit.file_path, hit.unit_number) for hit in best)
        )
    pairs = tuple(
        pair(hit.file_path, hit.unit_number)
        for hit in (hit_at(model.results, row) for row in range(rows))
    )
    return Outcome(total=model.total, pairs=pairs)


def view_model_outcome(
    service: SearchService, root: Path, case: ParityCase, *, grouped: bool = False
) -> Outcome:
    """Run a golden-style case through the search view model and read its result list."""
    model = make_model(service, grouped=grouped)
    model.set_query(case.text)
    if case.mode is SearchMode.FUZZY:  # the checkbox: switches the match to All words (D-093)
        model.set_fuzzy(True)
    else:
        model.set_mode(case.mode)
    model.set_types(() if case.kind is None else (case.kind,))
    model.set_folder(None if case.folder is None else root / case.folder)
    model.run()
    assert model.error is None, case.case_id
    return read_model(model, grouped=grouped)


@dataclass(frozen=True, slots=True)
class OptionCase:
    """One search with its options. ``browse`` is the expected browse flag of the answer."""

    case_id: str
    text: str
    match: MatchType = MatchType.ALL
    sort: SortOrder = SortOrder.RELEVANCE
    period: Period | None = None
    kind: FileKind | None = None
    browse: bool = False
    dates: tuple[date, date] | None = None
    default_match: bool = False  # no --match and no match set in the app (D-093)


def query_text(case: OptionCase) -> str:
    """The text the CLI gets: the words, then the inline ``date:`` filter of a period or range."""
    parts = [case.text] if case.text else []
    if case.period is not None:
        parts.append(f"date:{case.period.value}")
    if case.dates is not None:
        first, last = case.dates
        parts.append(f"date:{first.isoformat()}..{last.isoformat()}")
    return " ".join(parts)


def cli_reading(runner: CliRunner, case: OptionCase) -> Reading:
    """``docsearch --json search`` with the case's options (no ``--page``: read_cli adds it)."""
    args = ["--json", "search", "--no-group", query_text(case)]
    # a browse has no words, so the CLI refuses --match (D-093)
    if not (case.browse or case.default_match):
        args += ["--match", case.match.value]
    args += ["--sort", case.sort.value]
    if case.kind is not None:
        args += ["--type", case.kind.value]
    return read_cli(runner, args, grouped=False, label=case.case_id)


def app_reading(service: SearchService, case: OptionCase, today: date) -> Reading:
    """The same case through the search view model, which resolves periods on ``today``."""
    model = make_model(service, today=lambda: today)
    model.set_query(case.text)
    if not case.default_match:
        model.set_match(case.match)
    model.set_sort(case.sort)
    if case.period is not None:
        model.set_period(case.period)
    if case.dates is not None:
        model.set_dates(*case.dates)
    model.set_types(() if case.kind is None else (case.kind,))
    model.run()
    if model.error == ERROR_QUERY:
        return Reading(outcome=None)
    assert model.error is None, case.case_id
    return Reading(outcome=read_model(model, grouped=False), browse=model.showing_browse)


DAY_SPACING = 23  # file i (sorted by path) is i * 23 days older than today
NOON = time(12, 0)
MATCH_QUERIES = 6  # golden queries run with every match type
SORT_QUERIES = 4  # golden queries run with newest and oldest
PERIOD_QUERIES = 3  # golden queries run with every quick period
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


def spread_dates(root: Path, today: date) -> None:
    """Give each generated PDF under ``root`` a modified time at noon, ``i * 23`` days ago."""
    for index, path in enumerate(sorted(root.rglob("*.pdf"))):
        stamp = datetime.combine(today - timedelta(days=index * DAY_SPACING), NOON).timestamp()
        os.utime(path, (stamp, stamp))


def option_world(base: Path, today: date) -> World:
    """Set A generated under ``base`` and indexed, its modified times spread over two years."""
    return index_set(base, prepare=lambda root: spread_dates(root, today))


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
    dates = hand_set_cases(ordered[0].query, today)
    defaults = tuple(
        OptionCase(f"{query.id}-default", query.query, default_match=True)
        for query in ordered
        if len(query.query.split()) >= 2
    )[:MATCH_QUERIES]
    return OptionCases(matches, sorts, periods, tuple(browses), dates, defaults)


def hand_set_cases(text: str, today: date) -> tuple[OptionCase, ...]:
    """The two hand-set date range cases: words in the range, and a browse of the range."""
    days = (today - timedelta(days=OLDER_FROM_DAYS), today - timedelta(days=OLDER_TO_DAYS))
    return (
        OptionCase("dates-words", text, dates=days),
        OptionCase("dates-browse", "", dates=days, browse=True),
    )


def total_of(reading: Reading) -> int:
    """The total of a reading; 0 when the search was refused."""
    return reading.outcome.total if reading.outcome is not None else 0


def pairs_of(reading: Reading) -> tuple[Pair, ...]:
    """The first ``(file, page)`` pairs of a reading; empty when the search was refused."""
    return () if reading.outcome is None else reading.outcome.pairs


def most_hits(
    queries: Sequence[GoldenQuery], service: SearchService, today: date
) -> tuple[GoldenQuery, ...]:
    """The PERIOD_QUERIES golden queries with the most hits without a period (ties by id)."""
    totals = [
        (total_of(app_reading(service, OptionCase(q.id, q.query), today)), q.id, q) for q in queries
    ]
    totals.sort(key=lambda row: (-row[0], row[1]))
    return tuple(query for _, _, query in totals[:PERIOD_QUERIES])
