"""Accuracy report service: a golden list run against the live index (M6-T06).

``AccuracyService.run`` loads the golden file, runs every query through the search service of
the app, evaluates the requirement targets and writes ``accuracy.json`` and ``accuracy.md`` into
the output folder. Nothing leaves the PC: the index is read, and only the reports are written.
The folder of the golden file is the set root; its ``file`` entries are relative to it.

``make_searcher`` is the one place where a search is mapped to golden locations. The accuracy
tests (``tests/accuracy/golden_support.py``) use it too, so the mapping exists once.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from docsearch.accuracy.golden import (
    GoldenFormatError,
    GoldenQuery,
    Location,
    QueryOptions,
    load_golden,
)
from docsearch.accuracy.report import write_json, write_markdown
from docsearch.accuracy.runner import SearchFn, SearchRun, Targets, Verdict, evaluate, run_search
from docsearch.common.errors import DocSearchError
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import MatchType
from docsearch.search.engine import MAX_PAGE_SIZE
from docsearch.search.query import FilterSpec, SearchMode
from docsearch.services.search import SearchResult, SearchService, build_filters

JSON_NAME = "accuracy.json"
MD_NAME = "accuracy.md"
REPORT_TITLE = "DocSearch accuracy report"


class AccuracyError(DocSearchError):
    """An accuracy run could not finish. Subclasses tell the interface which exit code fits."""


class GoldenInputError(AccuracyError):
    """The golden file cannot be read or is not valid."""


class AccuracyIndexError(AccuracyError):
    """The index cannot be opened, so nothing can be searched."""


@dataclass(frozen=True)
class AccuracyOutcome:
    """The result of one run: scores, verdicts, whether all passed, and the report paths."""

    run: SearchRun
    verdicts: tuple[Verdict, ...]
    passed: bool
    json_path: Path
    md_path: Path


class AccuracyService:
    """Runs golden lists against the index behind ``search``. One instance serves many runs."""

    def __init__(self, search: SearchService) -> None:
        self._search = search

    def run(self, golden_path: Path, out_dir: Path, targets: Targets) -> AccuracyOutcome:
        """Run the golden list, compare with ``targets`` and write the reports into ``out_dir``."""
        queries = _load_queries(golden_path)
        self._check_index()
        searcher = make_searcher(self._search, golden_path.absolute().parent)
        run = run_search(queries, searcher)
        verdicts = evaluate(run, None, None, targets)
        json_path, md_path = write_reports(out_dir, run, verdicts)
        return AccuracyOutcome(
            run=run,
            verdicts=tuple(verdicts),
            passed=all(verdict.passed for verdict in verdicts),
            json_path=json_path,
            md_path=md_path,
        )

    def _check_index(self) -> None:
        """Open the index once before the run, so a broken index is one clear error."""
        try:
            self._search.corpus_counts()
        except DocSearchError as exc:
            raise AccuracyIndexError(exc.message, path=exc.path) from exc


def write_reports(out_dir: Path, run: SearchRun, verdicts: list[Verdict]) -> tuple[Path, Path]:
    """Write ``accuracy.json`` and ``accuracy.md`` into ``out_dir``, replacing older files."""
    json_path = out_dir / JSON_NAME
    md_path = out_dir / MD_NAME
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        write_json(
            json_path,
            title=REPORT_TITLE,
            search=run,
            text=None,
            completeness=None,
            verdicts=verdicts,
        )
        write_markdown(
            md_path,
            title=REPORT_TITLE,
            search=run,
            text=None,
            completeness=None,
            verdicts=verdicts,
        )
    except OSError as exc:
        raise AccuracyError("cannot write the accuracy report", path=out_dir) from exc
    return json_path, md_path


def _load_queries(golden_path: Path) -> list[GoldenQuery]:
    try:
        return load_golden(golden_path)
    except GoldenFormatError as exc:
        raise GoldenInputError(exc.message, path=exc.path) from exc
    except (OSError, UnicodeDecodeError) as exc:
        raise GoldenInputError("cannot read the golden file", path=golden_path) from exc


def make_searcher(service: SearchService, root: Path) -> SearchFn:
    """Adapt ``SearchService`` to the accuracy harness: options become modes, match types and
    filters, hits become locations relative to the set root (``/`` separators). A browse (a
    query with filters and no words) gives one file-level location per file (M11-T09)."""

    def search(text: str, options: QueryOptions) -> list[Location]:
        filters = _filters(options, root)
        if service.is_browse(text, filters=filters):
            hits = _all_pages(
                lambda page: service.browse_hits(
                    text, filters=filters, page=page, page_size=MAX_PAGE_SIZE
                )
            )
            return [_file_location(hit, root) for hit in hits]
        hits = all_hits(service, text, _mode(options), filters, match=options.match)
        return [_location(hit, root) for hit in hits]

    return search


def all_hits(
    service: SearchService,
    text: str,
    mode: SearchMode,
    filters: FilterSpec | None,
    *,
    match: MatchType = MatchType.ALL,
) -> list[SearchHit]:
    """Every hit of a search, walking the result pages until ``total`` is reached."""
    return _all_pages(
        lambda page: service.search(
            text, mode=mode, filters=filters, page=page, page_size=MAX_PAGE_SIZE, match=match
        )
    )


def _all_pages(fetch: Callable[[int], SearchResult]) -> list[SearchHit]:
    """Hits of every result page: ``fetch(page)`` for page 1, 2, ... until ``total`` is reached."""
    hits: list[SearchHit] = []
    page = 1
    while True:
        result = fetch(page)
        hits.extend(result.hits)
        if not result.hits or len(hits) >= result.total:
            return hits
        page += 1


def _mode(options: QueryOptions) -> SearchMode:
    if options.fuzzy:
        return SearchMode.FUZZY
    return SearchMode.EXACT if options.exact else SearchMode.NORMAL


def _filters(options: QueryOptions, root: Path) -> FilterSpec | None:
    kinds = (options.kind.value,) if options.kind is not None else ()
    folder = str(root / options.folder) if options.folder else None
    return build_filters(folder=folder, kinds=kinds)


def _location(hit: SearchHit, root: Path) -> Location:
    return Location(file=_relative(Path(hit.file_path), root), page=hit.unit_number)


def _file_location(hit: SearchHit, root: Path) -> Location:
    """A browsed file as a whole-file location (``page=None``): a browse has no pages."""
    return Location(file=_relative(Path(hit.file_path), root), page=None)


def _relative(path: Path, root: Path) -> str:
    """The path relative to the set root with ``/`` separators. A file outside the root keeps
    its full path, so it can never match a golden entry by accident."""
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()
