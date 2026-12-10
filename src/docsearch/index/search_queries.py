"""SQL for search: count and rank the pages matching a MATCH expression (M2-T10, M3-T10).

Only this module runs search SQL (architecture section 1). The caller passes the FTS table,
the MATCH text and a :class:`MatchScope` of plain values; this module never sees a query
object. Rows are ranked by ``bm25`` (lower is better in SQLite, so the score is negated).
Fuzzy search (M3-T10) takes candidate pages from ``pages_tri``; the search layer checks them.
Document text is returned to the caller and never logged here.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import (
    CorpusCounts,
    FileRank,
    FuzzyCandidate,
    FuzzyTerm,
    MatchScope,
    PageMatch,
)
from docsearch.index.db import IndexConnection

# FTS table -> bm25 column weights, in the column order of the table (D-030).
# pages_fts: (text_search, extra_tokens). A finance token is a precise code or amount, so a
# hit on it weighs twice as much as a hit on the words. pages_exact and pages_tri (contains
# search, M11-T01) have one column.
COLUMN_WEIGHTS: dict[str, str] = {
    "pages_fts": "1.0, 2.0",
    "pages_exact": "1.0",
    "pages_tri": "1.0",
}
# Most candidate pages read for one fuzzy search (M3-T10); the best-ranked by bm25 are kept.
FUZZY_CANDIDATE_CAP = 2000

_FROM = "FROM {table} JOIN pages ON pages.id = {table}.rowid JOIN files ON files.id = pages.file_id"
_SELECT_COLUMNS = (
    "files.path, files.kind, pages.number, pages.text_original, pages.text_search, "
    "pages.source, pages.ocr_conf, files.state"
)
# Position of the bm25 rank in a ``fetch`` row: the page columns come first (M5-T03 added state).
_RANK_INDEX = 8


def _check_table(table: str) -> None:
    if table not in COLUMN_WEIGHTS:
        raise ValueError(f"not a search table: {table!r}")


def _folder_pattern(folder: str) -> str:
    """LIKE pattern for ``folder`` and everything below it; ``\\`` is the LIKE escape."""
    escaped = folder.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return escaped + "\\\\%"


def _scope_sql(scope: MatchScope) -> tuple[str, tuple[object, ...]]:
    """AND-ed clauses for ``scope`` and their parameters, with a leading space when present."""
    clauses: list[str] = []
    params: list[object] = []
    if scope.folder is not None:
        clauses.append("files.path LIKE ? ESCAPE '\\'")
        params.append(_folder_pattern(scope.folder))
    if scope.kinds:
        clauses.append("files.kind IN (" + ",".join("?" * len(scope.kinds)) + ")")
        params.extend(scope.kinds)
    if scope.modified_from_ns is not None:
        clauses.append("files.mtime_ns >= ?")
        params.append(scope.modified_from_ns)
    if scope.modified_to_ns is not None:
        clauses.append("files.mtime_ns < ?")
        params.append(scope.modified_to_ns)
    sql = "".join(" AND " + clause for clause in clauses)
    return sql, tuple(params)


def _match_row(row: tuple[object, ...], score: float) -> PageMatch:
    source = TextSource(str(row[5]))
    confidence = None if row[6] is None else float(str(row[6]))
    return PageMatch(
        file_state=FileState(str(row[7])),
        file_path=Path(str(row[0])),
        kind=FileKind(str(row[1])),
        number=int(str(row[2])),
        text_original=str(row[3]),
        text_search=str(row[4]),
        source=source,
        ocr_confidence=confidence,
        score=score,
    )


def _file_rank(row: tuple[object, ...]) -> FileRank:
    """A ``fetch_files`` row: file id, best rank, page count, comma-joined unit numbers."""
    units = sorted(int(part) for part in str(row[3]).split(","))
    return FileRank(
        file_id=int(str(row[0])),
        best_rank=float(str(row[1])),
        hit_count=int(str(row[2])),
        units=tuple(units),
    )


def _candidate_sql(fuzzy: tuple[FuzzyTerm, ...], scope_sql: str) -> str:
    """Candidate rows: page id, search form, one exact flag per term; ranked and capped."""
    flags = ", ".join(
        f"(pages.id IN (SELECT rowid FROM pages_fts WHERE pages_fts MATCH ?)) AS e{index}"
        for index in range(len(fuzzy))
    )
    return (
        f"SELECT pages.id, pages.text_search, {flags} "
        "FROM pages_tri JOIN pages ON pages.id = pages_tri.rowid "
        "JOIN files ON files.id = pages.file_id "
        f"WHERE pages_tri MATCH ?{scope_sql} "
        "AND pages.id NOT IN (SELECT rowid FROM pages_fts WHERE pages_fts MATCH ?) "
        f"ORDER BY bm25(pages_tri) LIMIT {FUZZY_CANDIDATE_CAP}"
    )


class SqlMatchStore:
    """Runs the search queries on one connection. Implements ``MatchStore`` (search/engine.py)."""

    def __init__(self, conn: IndexConnection) -> None:
        self._conn = conn

    def count(self, table: str, match: str, scope: MatchScope) -> int:
        """Number of pages whose text matches ``match`` within ``scope``."""
        _check_table(table)
        scope_sql, scope_params = _scope_sql(scope)
        sql = f"SELECT COUNT(*) {_FROM.format(table=table)} WHERE {table} MATCH ?{scope_sql}"
        row = self._conn.execute(sql, (match, *scope_params)).fetchone()
        return int(str(row[0]))

    def fetch(
        self, table: str, match: str, scope: MatchScope, *, limit: int, offset: int
    ) -> tuple[PageMatch, ...]:
        """One page of matches, best first. Ties are broken by page id so paging is stable."""
        _check_table(table)
        scope_sql, scope_params = _scope_sql(scope)
        sql = (
            f"SELECT {_SELECT_COLUMNS}, bm25({table}, {COLUMN_WEIGHTS[table]}) AS rank "
            f"{_FROM.format(table=table)} "
            f"WHERE {table} MATCH ?{scope_sql} "
            "ORDER BY rank, pages.id LIMIT ? OFFSET ?"
        )
        rows: list[tuple[object, ...]] = self._conn.execute(
            sql, (match, *scope_params, limit, offset)
        ).fetchall()
        return tuple(_match_row(row, -float(str(row[_RANK_INDEX]))) for row in rows)

    def fuzzy_candidates(
        self, match: str, scope: MatchScope, fuzzy: tuple[FuzzyTerm, ...]
    ) -> Iterator[FuzzyCandidate]:
        """Pages outside the exact tier that share a candidate trigram of the first fuzzy word.

        ``match`` is the normal MATCH text: pages it already finds are excluded here, because
        they are the exact tier. The rows are streamed; the caller checks each one.
        """
        driver = next(term for term in fuzzy if term.candidates)
        scope_sql, scope_params = _scope_sql(scope)
        sql = _candidate_sql(fuzzy, scope_sql)
        params: tuple[object, ...] = (
            *(term.exact for term in fuzzy),
            " OR ".join(driver.candidates),
            *scope_params,
            match,
        )
        for row in self._conn.execute(sql, params):
            yield FuzzyCandidate(
                page_id=int(str(row[0])),
                text_search=str(row[1]),
                exact=tuple(bool(int(str(flag))) for flag in row[2:]),
            )

    def fetch_pages(self, page_ids: Sequence[int]) -> tuple[PageMatch, ...]:
        """The pages with these ids, in the order given (fuzzy tier, M3-T10)."""
        if not page_ids:
            return ()
        marks = ",".join("?" * len(page_ids))
        rows = self._conn.execute(
            f"SELECT pages.id, {_SELECT_COLUMNS} "
            f"FROM pages JOIN files ON files.id = pages.file_id WHERE pages.id IN ({marks})",
            tuple(page_ids),
        ).fetchall()
        by_id = {int(str(row[0])): _match_row(row[1:], 0.0) for row in rows}
        return tuple(by_id[page_id] for page_id in page_ids if page_id in by_id)

    def count_files(self, table: str, match: str, scope: MatchScope) -> int:
        """Number of files with at least one page whose text matches ``match`` in ``scope``."""
        _check_table(table)
        scope_sql, scope_params = _scope_sql(scope)
        sql = (
            f"SELECT COUNT(DISTINCT pages.file_id) {_FROM.format(table=table)} "
            f"WHERE {table} MATCH ?{scope_sql}"
        )
        row = self._conn.execute(sql, (match, *scope_params)).fetchone()
        return int(str(row[0]))

    def fetch_files(
        self, table: str, match: str, scope: MatchScope, *, limit: int, offset: int
    ) -> tuple[FileRank, ...]:
        """One page of files, best file first. Ties are broken by file id so paging is stable.

        The rank is computed in the inner query: FTS5 auxiliary functions cannot run inside
        an aggregate. The matching unit numbers come back as one ``group_concat`` per file.
        """
        _check_table(table)
        scope_sql, scope_params = _scope_sql(scope)
        # MATERIALIZED stops SQLite from flattening the rank into the aggregate, which it
        # rejects ("unable to use function bm25 in the requested context").
        ranked = (
            f"WITH ranked AS MATERIALIZED (SELECT pages.file_id AS file_id, "
            f"pages.number AS number, bm25({table}, {COLUMN_WEIGHTS[table]}) AS rank "
            f"{_FROM.format(table=table)} WHERE {table} MATCH ?{scope_sql}) "
        )
        sql = (
            ranked + "SELECT file_id, MIN(rank), COUNT(*), group_concat(number) "
            "FROM ranked GROUP BY file_id "
            "ORDER BY MIN(rank), file_id LIMIT ? OFFSET ?"
        )
        rows = self._conn.execute(sql, (match, *scope_params, limit, offset)).fetchall()
        return tuple(_file_rank(row) for row in rows)

    def fetch_in_files(
        self,
        table: str,
        match: str,
        scope: MatchScope,
        file_ids: Sequence[int],
        *,
        per_file: int,
    ) -> tuple[tuple[int, PageMatch], ...]:
        """The best ``per_file`` matching pages of each file, as ``(file id, page)`` pairs.

        Pairs are grouped by file, each file's pages best first (ties by page id). The score is
        the negated bm25 rank, as in :meth:`fetch`. The rank is a column of the inner query, so
        the window function only orders plain values.
        """
        _check_table(table)
        if not file_ids:
            return ()
        scope_sql, scope_params = _scope_sql(scope)
        marks = ",".join("?" * len(file_ids))
        inner = (
            f"SELECT pages.file_id AS fid, pages.id AS pid, {_SELECT_COLUMNS}, "
            f"bm25({table}, {COLUMN_WEIGHTS[table]}) AS rank "
            f"{_FROM.format(table=table)} WHERE {table} MATCH ?{scope_sql} "
            f"AND pages.file_id IN ({marks})"
        )
        sql = (
            f"WITH ranked AS MATERIALIZED ({inner}) "
            "SELECT fid, path, kind, number, text_original, text_search, source, ocr_conf, state, "
            "rank FROM (SELECT *, ROW_NUMBER() OVER "
            "(PARTITION BY fid ORDER BY rank, pid) AS pos FROM ranked) "
            "WHERE pos <= ? ORDER BY fid, pos"
        )
        params = (match, *scope_params, *file_ids, per_file)
        rows = self._conn.execute(sql, params).fetchall()
        return tuple((int(str(row[0])), _match_row(row[1:], -float(str(row[9])))) for row in rows)

    def file_ids_with_match(
        self, table: str, match: str, scope: MatchScope, file_ids: Sequence[int]
    ) -> frozenset[int]:
        """The ids among ``file_ids`` that have at least one page matching ``match``."""
        _check_table(table)
        if not file_ids:
            return frozenset()
        scope_sql, scope_params = _scope_sql(scope)
        marks = ",".join("?" * len(file_ids))
        sql = (
            f"SELECT DISTINCT pages.file_id {_FROM.format(table=table)} "
            f"WHERE {table} MATCH ?{scope_sql} AND pages.file_id IN ({marks})"
        )
        rows = self._conn.execute(sql, (match, *scope_params, *file_ids)).fetchall()
        return frozenset(int(str(row[0])) for row in rows)

    def page_locations(self, page_ids: Sequence[int]) -> dict[int, tuple[int, int]]:
        """Page id -> ``(file id, unit number)`` for the pages with these ids (fuzzy tier)."""
        if not page_ids:
            return {}
        marks = ",".join("?" * len(page_ids))
        rows = self._conn.execute(
            f"SELECT id, file_id, number FROM pages WHERE id IN ({marks})", tuple(page_ids)
        ).fetchall()
        return {int(str(row[0])): (int(str(row[1])), int(str(row[2]))) for row in rows}

    def corpus_counts(self) -> CorpusCounts:
        """Files that are not failures, and the pages stored for all files."""
        files = self._conn.execute(
            "SELECT COUNT(*) FROM files WHERE state <> ?", (FileState.FAILED.value,)
        ).fetchone()
        pages = self._conn.execute("SELECT COUNT(*) FROM pages").fetchone()
        return CorpusCounts(files=int(str(files[0])), pages=int(str(pages[0])))
