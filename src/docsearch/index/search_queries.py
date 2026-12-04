"""SQL for search: count and rank the pages matching a MATCH expression (M2-T10).

Only this module runs search SQL (architecture section 1). The caller passes the FTS table,
the MATCH text and a :class:`MatchScope` of plain values; this module never sees a query
object. Rows are ranked by ``bm25`` (lower is better in SQLite, so the score is negated).
Document text is returned to the caller and never logged here.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import CorpusCounts, MatchScope, PageMatch
from docsearch.index.db import IndexConnection

# FTS table -> bm25 column weights, in the column order of the table (D-030).
# pages_fts: (text_search, extra_tokens). A finance token is a precise code or amount, so a
# hit on it weighs twice as much as a hit on the words. pages_exact has one column.
COLUMN_WEIGHTS: dict[str, str] = {"pages_fts": "1.0, 2.0", "pages_exact": "1.0"}

_FROM = "FROM {table} JOIN pages ON pages.id = {table}.rowid JOIN files ON files.id = pages.file_id"
_SELECT_COLUMNS = (
    "files.path, files.kind, pages.number, pages.text_original, pages.text_search, "
    "pages.source, pages.ocr_conf"
)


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
        file_path=Path(str(row[0])),
        kind=FileKind(str(row[1])),
        number=int(str(row[2])),
        text_original=str(row[3]),
        text_search=str(row[4]),
        source=source,
        ocr_confidence=confidence,
        score=score,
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
        return tuple(_match_row(row, -float(str(row[7]))) for row in rows)

    def corpus_counts(self) -> CorpusCounts:
        """Files that are not failures, and the pages stored for all files."""
        files = self._conn.execute(
            "SELECT COUNT(*) FROM files WHERE state <> ?", (FileState.FAILED.value,)
        ).fetchone()
        pages = self._conn.execute("SELECT COUNT(*) FROM pages").fetchone()
        return CorpusCounts(files=int(str(files[0])), pages=int(str(pages[0])))
