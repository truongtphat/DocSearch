"""Feature baseline, part 1 (M14-T23): search results, advanced options and grouping.

Each test drives a row of the M14 feature map through the search view model and the CLI on the
synthetic set A index, and asserts the hits, totals and order. Features are reached through
``baseline_locators``.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.search_spec import MatchType
from docsearch_testkit.golden_gen import build_golden
from tests.gui.baseline_locators import locate
from tests.gui.baseline_support import first_hit_case, golden, indexed, world  # noqa: F401 - pytest fixtures and helpers from baseline_support
from tests.gui.parity_support import (
    COMPARED_HITS,
    OptionCase,
    OptionCases,
    ParityCase,
    Reading,
    World,
    app_reading,
    build_option_cases,
    cli_outcome,
    cli_reading,
    make_model,
    most_hits,
    option_world,
    total_of,
    use_index,
    view_model_outcome,
)

pytestmark = pytest.mark.gui

SearchService = locate("search_service")


pytestmark = pytest.mark.gui


MATCH_QUERIES = 6


@dataclass(frozen=True, slots=True)
class OptionReadings:
    """Every option case read through the CLI and through the view model, once."""

    cases: OptionCases
    cli: dict[str, Reading]
    app: dict[str, Reading]
    unfiltered: dict[str, Reading]


@pytest.fixture(scope="module")
def options(tmp_path_factory: pytest.TempPathFactory) -> OptionReadings:
    today = date.today()
    indexed = option_world(tmp_path_factory.mktemp("baseline_options"), today)  # noqa: F811 - pytest fixture from baseline_support
    queries = tuple(sorted(build_golden(indexed.root), key=lambda query: query.id))
    runner = CliRunner()
    with pytest.MonkeyPatch.context() as patch:
        use_index(indexed, patch)
        service = SearchService(Settings())
        cases = build_option_cases(queries, today, most_hits(queries, service, today))
        every = (
            *cases.matches,
            *cases.sorts,
            *cases.periods,
            *cases.browses,
            *cases.dates,
            *cases.defaults,
        )
        cli = {case.case_id: cli_reading(runner, case) for case in every}
        app_map = {case.case_id: app_reading(service, case, today) for case in every}
        unfiltered = {
            query.id: app_reading(service, OptionCase(query.id, query.query), today)
            for query in queries
        }
    return OptionReadings(cases, cli, app_map, unfiltered)


def _match_case_id(query_id: str, match: MatchType) -> str:
    return f"{query_id}-match-{match.value}"


def test_search_results_and_counts(indexed: World, golden: tuple[GoldenQuery, ...]) -> None:  # noqa: F811 - pytest fixture from baseline_support
    case = first_hit_case(golden, indexed.root)
    cli = cli_outcome(CliRunner(), indexed.root, case)
    app_side = view_model_outcome(SearchService(Settings()), indexed.root, case)

    assert cli == app_side
    assert app_side.total > 0
    assert len(app_side.pairs) == min(app_side.total, COMPARED_HITS)
    assert all(Path(path).is_relative_to(indexed.root) for path, _ in app_side.pairs)
    assert all(page >= 1 for _, page in app_side.pairs)


def test_advanced_options(
    options: OptionReadings,
    indexed: World,  # noqa: F811 - pytest fixture from baseline_support
    golden: tuple[GoldenQuery, ...],  # noqa: F811 - pytest fixture from baseline_support
) -> None:
    # Every option case gives the same hits and totals in the CLI and in the view model.
    mismatches = [name for name in options.cli if options.cli[name] != options.app[name]]
    assert mismatches == []

    # Match type changes the result set: for some query the match types differ in total.
    totals_by_query: dict[str, set[int]] = defaultdict(set)
    for query in golden[:MATCH_QUERIES]:
        for match in MatchType:
            totals_by_query[query.id].add(total_of(options.app[_match_case_id(query.id, match)]))
    assert any(len(totals) > 1 for totals in totals_by_query.values())

    # Newest and oldest give the same hits in another order for some query.
    reordered = [
        query.id
        for query in golden[:4]
        if options.app[f"{query.id}-sort-newest"].outcome
        != options.app[f"{query.id}-sort-oldest"].outcome
    ]
    assert reordered

    # A period narrows the hits of its query; for some period the narrowing is real.
    narrowed: list[bool] = []
    for case in options.cases.periods:
        query_id = case.case_id.split("-period-")[0]
        whole = total_of(options.unfiltered[query_id])
        assert total_of(options.app[case.case_id]) <= whole
        narrowed.append(total_of(options.app[case.case_id]) < whole)
    assert any(narrowed)

    # Browses list files by their filters, and say so.
    assert all(options.app[case.case_id].browse for case in options.cases.browses)
    assert total_of(options.app["browse-type-pdf"]) > 0

    # The hand-set range: words inside it are a subset of the same words without a range.
    assert total_of(options.app["dates-words"]) <= total_of(options.unfiltered[golden[0].id])

    # Folder and type filters: the same result in both interfaces, and a narrower set.
    runner = CliRunner()
    service = SearchService(Settings())
    plain = first_hit_case(golden, indexed.root)
    plain_outcome = view_model_outcome(service, indexed.root, plain)
    folder = Path(plain_outcome.pairs[0][0]).parent.relative_to(indexed.root)
    in_folder = ParityCase(plain.case_id, plain.text, plain.mode, None, folder.as_posix())
    folder_outcome = view_model_outcome(service, indexed.root, in_folder)
    assert cli_outcome(runner, indexed.root, in_folder) == folder_outcome
    assert 0 < folder_outcome.total <= plain_outcome.total
    assert all(Path(path).is_relative_to(indexed.root / folder) for path, _ in folder_outcome.pairs)

    pdf_only = ParityCase(plain.case_id, plain.text, plain.mode, FileKind.PDF, None)
    pdf_outcome = view_model_outcome(service, indexed.root, pdf_only)
    assert cli_outcome(runner, indexed.root, pdf_only) == pdf_outcome
    assert pdf_outcome.total <= plain_outcome.total
    assert all(path.endswith(".pdf") for path, _ in pdf_outcome.pairs)


def test_group_by_file(indexed: World, golden: tuple[GoldenQuery, ...]) -> None:  # noqa: F811 - pytest fixture from baseline_support
    case = first_hit_case(golden, indexed.root)
    service = SearchService(Settings())
    runner = CliRunner()

    grouped_cli = cli_outcome(runner, indexed.root, case, grouped=True)
    grouped_app = view_model_outcome(service, indexed.root, case, grouped=True)
    flat_app = view_model_outcome(service, indexed.root, case)

    assert grouped_cli == grouped_app
    assert grouped_app.total <= flat_app.total
    files = [path for path, _ in grouped_app.pairs]
    assert len(set(files)) == len(files), "one row per file"

    model = make_model(service)
    model.set_query(case.text)
    model.set_grouped(True)
    model.run()
    assert model.grouped is True
    assert model.total == grouped_app.total
    model.set_grouped(False)
    model.run()
    assert model.grouped is False
    assert model.total == flat_app.total
