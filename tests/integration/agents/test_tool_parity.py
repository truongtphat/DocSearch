"""MCP tool parity: ``search_documents`` and ``index_status`` give what the CLI gives (M12-T09).

The same set A, indexed once with spread modified dates, is read two ways. The CLI reading is
``docsearch --json search --no-group`` (``cli_reading``). The tool reading calls
``search_documents`` through a real :class:`McpSession` over the same index, with the arguments
of :func:`tool_arguments`. Both must give the same total, the same browse flag and the same
ordered ``(file, page)`` pairs of the first hits. The cases are the GUI option cases
(``tests/gui/parity_support``). ``index_status`` must equal ``docsearch --json status`` on every
key the two share.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Final

import pytest
from typer.testing import CliRunner

from docsearch.agent_tools import MAX_LIMIT, build_registry
from docsearch.cli.app import app
from docsearch.cli.output import ExitCode
from docsearch.common.paths import DB_FILE_NAME
from docsearch.config.settings import AgentSettings, Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.domain.search_spec import SortOrder
from docsearch.mcp.limits import CallRateLimiter
from docsearch.mcp.session import McpSession
from docsearch.services.contracts import ContractService
from docsearch.services.invoice_list import InvoiceListService
from docsearch.services.page_text import PageTextService
from docsearch.services.search import SearchService
from docsearch.services.status import StatusService
from docsearch_testkit.golden_gen import build_golden
from tests.gui.parity_support import (
    COMPARED_HITS,
    OptionCase,
    Outcome,
    Pair,
    Reading,
    World,
    build_option_cases,
    cli_reading,
    most_hits,
    option_world,
    pair,
    pairs_of,
    total_of,
    use_index,
)
from tests.unit.agent_tools._agent_seed import connect_to
from tests.unit.mcp._mcp_support import (
    EXAMPLE_AGENT,
    EXAMPLE_VERSION,
    SettingsStore,
    build_access,
    result_of,
    tool_call,
)

MIN_MATCH_TYPES_WITH_HITS: Final = 3
MIN_PERIODS_NON_EMPTY: Final = 5
MIN_WORDS_PERIODS_NON_EMPTY: Final = 12  # of the 24 words+period cases (3 queries x 8 periods)
TOOL_LIMIT: Final = MAX_LIMIT  # the tool caps the page size; pages are read until enough rows
SEARCH_TOOL: Final = "search_documents"
STATUS_TOOL: Final = "index_status"
# The top-level keys that report_to_dict and index_status both carry, and the ocr keys both carry.
SHARED_STATUS_KEYS: Final = ("files_by_kind", "files_by_state", "indexed", "ocr", "pages")
SHARED_OCR_KEYS: Final = ("done", "failed", "paused", "running", "total")
RATE_LIMIT_NOT_UNDER_TEST: Final = 100_000


@dataclass(frozen=True, slots=True)
class Compared:
    """One case with the CLI's reading and the tool's reading of it."""

    case: OptionCase
    cli: Reading
    tool: Reading

    @property
    def mismatch(self) -> bool:
        return self.cli != self.tool or self.tool.browse != self.case.browse


@dataclass(frozen=True, slots=True)
class Groups:
    """The compared cases of each group, in the order of :class:`OptionCases`."""

    matches: tuple[Compared, ...]
    sorts: tuple[Compared, ...]
    periods: tuple[Compared, ...]
    browses: tuple[Compared, ...]
    dates: tuple[Compared, ...]
    defaults: tuple[Compared, ...]


@dataclass(frozen=True, slots=True)
class ParityWorld:
    """The indexed set (its root and index folder), the tool session and the day of the run."""

    indexed: World
    session: McpSession
    today: date


def tool_arguments(case: OptionCase) -> dict[str, object]:
    """The ``search_documents`` arguments of an option case (paging is added by the reader).

    The query is the case's words only. The period and the hand-set range are the tool's own
    ``period``, ``from`` and ``to`` arguments; the CLI gets them inline as ``date:`` words, so
    both input styles are compared. ``match`` is sent only for a search with words and an
    explicit match type: a browse and the default search omit it, as the CLI does. ``sort`` is
    always sent and ``type`` when the case has a file type.
    """
    arguments: dict[str, object] = {"query": case.text, "sort": case.sort.value}
    if not (case.browse or case.default_match):
        arguments["match"] = case.match.value
    if case.period is not None:
        arguments["period"] = case.period.value
    if case.dates is not None:
        first, last = case.dates
        arguments["from"] = first.isoformat()
        arguments["to"] = last.isoformat()
    if case.kind is not None:
        arguments["type"] = case.kind.value
    return arguments


def tool_session(db: Path, root: Path, today: date) -> McpSession:
    """A real MCP session over the index ``db`` of set A under ``root``. Example Agent is
    approved for file details only; the rate limit is not under test here."""
    settings = Settings(
        roots=(root,), agents=AgentSettings(enabled=True, warning_version=WARNING_VERSION)
    )
    access = build_access(db, SettingsStore(settings))
    access.seen(EXAMPLE_AGENT, EXAMPLE_VERSION)
    access.approve(EXAMPLE_AGENT, allow_text=False, accepted_version=WARNING_VERSION)
    search = SearchService(settings, connect=connect_to(db), today=lambda: today)
    registry = build_registry(
        search=search,
        pages=PageTextService(connect=connect_to(db)),
        status=StatusService(connect=connect_to(db), exists=lambda: True),
        roots=settings.roots,
        invoices=InvoiceListService(connect_to(db), today=date.today, index_exists=lambda: True),
        contracts=ContractService(connect_to(db), index_exists=lambda: True),
    )
    limiter = CallRateLimiter(max_calls=RATE_LIMIT_NOT_UNDER_TEST)
    return McpSession(registry, access, limiter=limiter)


def call_tool(session: McpSession, name: str, arguments: dict[str, object]) -> dict[str, Any]:
    """Call one tool through the session and return its ``tools/call`` result."""
    payload: dict[str, Any] = result_of(session.handle(tool_call(name, arguments)))
    return payload


def _path_of(row: dict[str, Any], roots: Sequence[Path]) -> Path:
    """The full path of a shown file: its indexed folder, its folder below it, its name."""
    root = roots[int(row["indexed_folder"]) - 1]
    return Path(root) / str(row["folder"]) / str(row["file_name"])


def tool_reading(session: McpSession, roots: Sequence[Path], case: OptionCase) -> Reading:
    """Read a case through ``search_documents`` page by page, as ``read_cli`` does.

    A tool error (a refused query) gives ``Reading(outcome=None)``. A browse lists files: each
    file is ``(path, 1)``, as the CLI's browse rows are. Otherwise each hit is ``(path, page)``.
    ``total`` is ``total_files`` for a browse and ``total`` otherwise.
    """
    pairs: list[Pair] = []
    total = 0
    browse = False
    page = 1
    while True:
        arguments = {**tool_arguments(case), "limit": TOOL_LIMIT, "page": page}
        payload = call_tool(session, SEARCH_TOOL, arguments)
        if payload["isError"] is True:
            return Reading(outcome=None)
        data: dict[str, Any] = payload["structuredContent"]
        browse = data["browse"] is True
        rows: list[dict[str, Any]] = data["files"] if browse else data["hits"]
        total = int(data["total_files"] if browse else data["total"])
        for row in rows:
            unit = 1 if browse else int(row["page"])
            pairs.append(pair(_path_of(row, roots), unit))
        if not rows or len(pairs) >= min(total, COMPARED_HITS):
            break
        page += 1
    outcome = Outcome(total=total, pairs=tuple(pairs[:COMPARED_HITS]))
    return Reading(outcome=outcome, browse=browse)


def _compare(
    cases: Sequence[OptionCase], runner: CliRunner, world: ParityWorld
) -> tuple[Compared, ...]:
    roots = (world.indexed.root,)
    return tuple(
        Compared(
            case,
            cli_reading(runner, case),
            tool_reading(world.session, roots, case),
        )
        for case in cases
    )


@pytest.fixture(scope="module")
def world(tmp_path_factory: pytest.TempPathFactory) -> ParityWorld:
    """Set A indexed with its dates spread, and a tool session over that index."""
    today = date.today()
    indexed = option_world(tmp_path_factory.mktemp("tool_parity"), today)
    session = tool_session(indexed.data_dir / DB_FILE_NAME, indexed.root, today)
    return ParityWorld(indexed=indexed, session=session, today=today)


@pytest.fixture(scope="module")
def groups(world: ParityWorld) -> Groups:
    """Every option case read through the CLI and through the tool, once each."""
    queries = sorted(build_golden(world.indexed.root), key=lambda query: query.id)
    runner = CliRunner()
    with pytest.MonkeyPatch.context() as patch:
        use_index(world.indexed, patch)
        service = SearchService(Settings())
        cases = build_option_cases(queries, world.today, most_hits(queries, service, world.today))
        result = Groups(
            matches=_compare(cases.matches, runner, world),
            sorts=_compare(cases.sorts, runner, world),
            periods=_compare(cases.periods, runner, world),
            browses=_compare(cases.browses, runner, world),
            dates=_compare(cases.dates, runner, world),
            defaults=_compare(cases.defaults, runner, world),
        )
    if date.today() != world.today:
        pytest.skip("the date changed during the run; periods may resolve on different days")
    return result


def _mismatches(rows: Sequence[Compared]) -> list[str]:
    return [row.case.case_id for row in rows if row.mismatch]


def test_every_match_type_gives_the_same_hits_in_cli_and_tool(groups: Groups) -> None:
    assert groups.matches
    mismatches = _mismatches(groups.matches)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.matches)} match cases differ"


def test_newest_and_oldest_give_the_same_order_in_cli_and_tool(groups: Groups) -> None:
    assert groups.sorts
    mismatches = _mismatches(groups.sorts)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.sorts)} sort cases differ"


def test_every_period_gives_the_same_hits_in_cli_and_tool(groups: Groups) -> None:
    assert groups.periods
    mismatches = _mismatches(groups.periods)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.periods)} period cases differ"


def test_browse_gives_the_same_files_in_cli_and_tool(groups: Groups) -> None:
    """Browses by period, by type and by period with oldest first."""
    assert groups.browses
    mismatches = _mismatches(groups.browses)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.browses)} browse cases differ"


def test_hand_set_dates_give_the_same_results_in_cli_and_tool(groups: Groups) -> None:
    assert len(groups.dates) == 2
    mismatches = _mismatches(groups.dates)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.dates)} date cases differ"


def test_the_default_search_gives_the_same_hits_in_cli_and_tool(groups: Groups) -> None:
    """No --match and no match argument: the exact phrase (D-093) on both sides."""
    assert groups.defaults
    mismatches = _mismatches(groups.defaults)
    assert mismatches == [], f"{len(mismatches)} of {len(groups.defaults)} default cases differ"
    assert any(total_of(row.tool) > 0 for row in groups.defaults)


def test_the_cases_are_not_trivially_empty(groups: Groups) -> None:
    """Guards: hits on both sides for several match types and for most match cases, several
    non-empty periods, and newest and oldest ordering differently for at least one search."""
    with_hits = [row for row in groups.matches if total_of(row.cli) > 0 and total_of(row.tool) > 0]
    assert len(with_hits) * 2 > len(groups.matches), (
        f"only {len(with_hits)} of {len(groups.matches)} match cases have hits on both sides"
    )
    types_with_hits = {row.case.match for row in with_hits}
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
    non_empty = [row for row in plain_periods if total_of(row.tool) > 0]
    assert len(non_empty) >= MIN_PERIODS_NON_EMPTY, (
        f"only {len(non_empty)} of {len(plain_periods)} periods select files"
    )
    words_with_period = [
        row for row in groups.periods if total_of(row.cli) > 0 and total_of(row.tool) > 0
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
        and pairs_of(row.tool)
        != pairs_of(newest_by_query[row.case.case_id.removesuffix("-sort-oldest")].tool)
    ]
    assert reordered, "newest and oldest give the same order for every search"


def _cli_status(indexed: World) -> dict[str, Any]:
    """``docsearch --json status`` over the index of the run."""
    with pytest.MonkeyPatch.context() as patch:
        use_index(indexed, patch)
        result = CliRunner().invoke(app, ["--json", "status"])
    assert result.exit_code == ExitCode.OK, result.output
    payload: dict[str, Any] = json.loads(result.stdout)
    return payload


def _tool_status(session: McpSession) -> dict[str, Any]:
    payload = call_tool(session, STATUS_TOOL, {})
    assert payload["isError"] is False
    data: dict[str, Any] = payload["structuredContent"]
    return data


def test_index_status_equals_cli_status_json(world: ParityWorld) -> None:
    cli = _cli_status(world.indexed)
    tool = _tool_status(world.session)
    shared = tuple(sorted(key for key in tool if key in cli))
    assert shared == SHARED_STATUS_KEYS, f"shared keys are {shared}"
    for key in shared:
        if key != "ocr":
            assert tool[key] == cli[key], key
    shared_ocr = tuple(sorted(key for key in tool["ocr"] if key in cli["ocr"]))
    assert shared_ocr == SHARED_OCR_KEYS, f"shared ocr keys are {shared_ocr}"
    for key in shared_ocr:
        assert tool["ocr"][key] == cli["ocr"][key], f"ocr.{key}"
    assert cli["indexed"] is True
    assert tool["pages"] > 0
