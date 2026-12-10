"""CLI and desktop app parity: the search view model and ``docsearch search --json`` return the
same ordered hits for every golden query (M5-T10).

Set A is generated in a temporary folder and indexed once with the real ``index`` command. The
CLI and the view model both read that index through the app-data folder (``DOCSEARCH_DATA_DIR``),
so they search the same database. Every golden query runs through both interfaces; the ordered
``(file, page)`` pairs of the first 100 hits and the totals must be equal.

The generated golden list only has normal searches, so exact and fuzzy cases are made from its
first queries (accented ones for exact). Those cases exist only in this test.
"""

from __future__ import annotations

import json
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path

import pytest
from typer.testing import CliRunner

from docsearch.accuracy.golden import GoldenQuery, QueryOptions
from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind
from docsearch.domain.models import FileGroup, SearchHit
from docsearch.gui.viewmodels.background import run_now
from docsearch.gui.viewmodels.result_model import ResultModel
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.search.query import SearchMode
from docsearch.services.search import SearchService
from docsearch.services.status import default_index_exists
from docsearch_testkit.golden_gen import build_golden
from docsearch_testkit.pdf_gen import generate_set_a
from tests.gui.search_fakes import FakeStatusSource, english_catalog

pytestmark = pytest.mark.gui

ENV_CONFIG = "DOCSEARCH_CONFIG"
SET_DOCUMENTS = 30  # the same set A size as tests/accuracy/test_golden_text.py
COMPARED_HITS = 100
MODE_CASES = 5  # golden queries reused as exact searches and as fuzzy searches
ACCENT_TAG = "accents"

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
class World:
    """The generated set, its index folder and the cases compared on it."""

    root: Path
    data_dir: Path
    cases: tuple[ParityCase, ...]


def _mode(options: QueryOptions) -> SearchMode:
    if options.fuzzy:
        return SearchMode.FUZZY
    return SearchMode.EXACT if options.exact else SearchMode.NORMAL


def _case_of(query: GoldenQuery) -> ParityCase:
    return ParityCase(
        case_id=query.id,
        text=query.query,
        mode=_mode(query.options),
        kind=query.options.kind,
        folder=query.options.folder,
    )


def build_cases(queries: Sequence[GoldenQuery]) -> tuple[ParityCase, ...]:
    """Every golden query as written, then exact and fuzzy variants of some of them."""
    ordered = sorted(queries, key=lambda query: query.id)
    plain = [_case_of(query) for query in ordered]
    accented = [query for query in ordered if ACCENT_TAG in query.tags]
    exact = [
        replace(_case_of(query), case_id=f"{query.id}-exact", mode=SearchMode.EXACT)
        for query in accented[:MODE_CASES]
    ]
    fuzzy = [
        replace(_case_of(query), case_id=f"{query.id}-fuzzy", mode=SearchMode.FUZZY)
        for query in ordered[:MODE_CASES]
    ]
    typos = [
        replace(
            _case_of(query),
            case_id=f"{query.id}-typo",
            text=_drop_one_mark(query.query),
            mode=SearchMode.FUZZY,
        )
        for query in accented[:MODE_CASES]
    ]
    return tuple(plain + exact + fuzzy + typos)


def _drop_one_mark(text: str) -> str:
    """The query with one diacritic removed from its first accented letter (a typed typo)."""
    decomposed = unicodedata.normalize("NFD", text)
    index = next((i for i, ch in enumerate(decomposed) if unicodedata.category(ch) == "Mn"), None)
    if index is None:
        return text
    return unicodedata.normalize("NFC", decomposed[:index] + decomposed[index + 1 :])


@pytest.fixture(scope="module")
def _indexed(tmp_path_factory: pytest.TempPathFactory) -> World:
    """Set A generated and indexed once for the module, through the CLI ``index`` command."""
    base = tmp_path_factory.mktemp("parity")
    root = base / "set_a"
    data_dir = base / "app-data"
    generate_set_a(root, count=SET_DOCUMENTS)
    queries = build_golden(root)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv(ENV_DATA_DIR, str(data_dir))
        patch.delenv(ENV_CONFIG, raising=False)
        indexed = CliRunner().invoke(app, ["--json", "index", str(root)])
    assert indexed.exit_code == ExitCode.OK
    return World(root=root, data_dir=data_dir, cases=build_cases(queries))


@pytest.fixture
def world(_indexed: World, monkeypatch: pytest.MonkeyPatch) -> World:
    """The module's index, with the app-data folder pointed at it for this test."""
    monkeypatch.setenv(ENV_DATA_DIR, str(_indexed.data_dir))
    monkeypatch.delenv(ENV_CONFIG, raising=False)
    return _indexed


def _cli_args(root: Path, case: ParityCase, *, grouped: bool = False) -> list[str]:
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


def _pair(path: str | Path, unit_number: int) -> Pair:
    return (str(Path(path)), unit_number)


def cli_outcome(
    runner: CliRunner, root: Path, case: ParityCase, *, grouped: bool = False
) -> Outcome:
    """Run ``search --json`` page by page (the CLI page size) until the first rows are read.

    Ungrouped, the rows are hits: ``(file, page)``. Grouped, the rows are files: ``(file, best
    page)``; ``total`` is then the number of files.
    """
    pairs: list[Pair] = []
    total = 0
    page = 1
    while True:
        result = runner.invoke(app, [*_cli_args(root, case, grouped=grouped), "--page", str(page)])
        payload = json.loads(result.stdout)
        rows = payload["files"] if grouped else payload["hits"]
        total = int(payload["total_files"] if grouped else payload["total"])
        # D-083: a search with nothing found exits 5; the JSON is still complete.
        expected = ExitCode.NO_RESULTS if total == 0 else ExitCode.OK
        assert result.exit_code == expected, case.case_id
        for item in rows:
            unit = item["best_unit"] if grouped else item["unit_number"]
            pairs.append(_pair(item["path"], unit))
        if not rows or len(pairs) >= min(total, COMPARED_HITS):
            break
        page += 1
    return Outcome(total=total, pairs=tuple(pairs[:COMPARED_HITS]))


def _hit_at(results: ResultModel, row: int) -> SearchHit:
    """The hit on ``row``. A page that is not loaded yet is loaded by the (synchronous) runner
    during the first call, so the second call returns it."""
    hit = results.hit_at(row)
    if hit is None:
        hit = results.hit_at(row)
    assert hit is not None
    return hit


def _best_at(files: ResultModel[FileGroup], row: int) -> SearchHit:
    """The best hit of the file on ``row`` (a grouped list row); loads the page if needed."""
    group = files.hit_at(row)
    if group is None:
        group = files.hit_at(row)
    assert group is not None
    return group.best


def view_model_outcome(
    service: SearchService, root: Path, case: ParityCase, *, grouped: bool = False
) -> Outcome:
    """Run the case through the search view model and read its result list."""
    model = SearchViewModel(
        service=service,
        status=FakeStatusSource(),
        index_exists=default_index_exists,
        catalog=english_catalog(),
        runner=run_now,
        grouped=grouped,
    )
    model.set_query(case.text)
    model.set_mode(case.mode)
    model.set_types(() if case.kind is None else (case.kind,))
    model.set_folder(None if case.folder is None else root / case.folder)
    model.run()
    assert model.error is None, case.case_id
    rows = min(model.total, COMPARED_HITS)
    if grouped:
        best = (_best_at(model.files, row) for row in range(rows))
        return Outcome(
            total=model.total, pairs=tuple(_pair(hit.file_path, hit.unit_number) for hit in best)
        )
    pairs = tuple(
        _pair(hit.file_path, hit.unit_number)
        for hit in (_hit_at(model.results, row) for row in range(rows))
    )
    return Outcome(total=model.total, pairs=pairs)


def test_every_golden_query_gives_the_same_ordered_hits_in_cli_and_app(world: World) -> None:
    assert world.cases
    runner = CliRunner()
    service = SearchService(Settings())
    mismatches: list[str] = []
    for case in world.cases:
        cli = cli_outcome(runner, world.root, case)
        app_side = view_model_outcome(service, world.root, case)
        if cli != app_side:
            mismatches.append(case.case_id)
    assert mismatches == [], f"{len(mismatches)} of {len(world.cases)} differ"


FUZZY_MIN_CASES = 3


def test_every_golden_query_gives_the_same_grouped_files_in_cli_and_app(world: World) -> None:
    """Grouped (the default): one row per file, in the same order, with the same totals."""
    runner = CliRunner()
    service = SearchService(Settings())
    mismatches = [
        case.case_id
        for case in world.cases
        if cli_outcome(runner, world.root, case, grouped=True)
        != view_model_outcome(service, world.root, case, grouped=True)
    ]
    assert mismatches == [], f"{len(mismatches)} of {len(world.cases)} grouped cases differ"
    grouped_with_hits = [
        case
        for case in world.cases
        if view_model_outcome(service, world.root, case, grouped=True).total > 0
    ]
    assert len(grouped_with_hits) >= FUZZY_MIN_CASES


def test_fuzzy_queries_give_the_same_ordered_hits_in_cli_and_app(world: World) -> None:
    """The fuzzy mode (the spelling checkbox) gives identical ordered hits in both interfaces."""
    fuzzy = [case for case in world.cases if case.mode is SearchMode.FUZZY]
    assert len(fuzzy) >= FUZZY_MIN_CASES
    assert any(case.case_id.endswith("-typo") for case in fuzzy)
    runner = CliRunner()
    service = SearchService(Settings())
    mismatches = [
        case.case_id
        for case in fuzzy
        if cli_outcome(runner, world.root, case) != view_model_outcome(service, world.root, case)
    ]
    assert mismatches == [], f"{len(mismatches)} of {len(fuzzy)} fuzzy cases differ"


def test_each_mode_has_enough_compared_cases_and_some_return_hits(world: World) -> None:
    service = SearchService(Settings())
    counts = Counter(case.mode for case in world.cases)
    with_hits = Counter(
        case.mode for case in world.cases if view_model_outcome(service, world.root, case).total > 0
    )

    for mode in SearchMode:
        assert counts[mode] >= 3, mode.value
        assert with_hits[mode] >= 3, mode.value
