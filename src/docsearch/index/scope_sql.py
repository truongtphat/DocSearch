"""SQL clauses for the file filters of a search or browse (moved here in M11-T03).

Both search and browse add the same clauses on ``files``, so they live here once. Values are
always bound parameters; only the fixed clause text is built in code. Only ``index/`` runs SQL.
"""

from __future__ import annotations

from docsearch.domain.models import MatchScope


def folder_pattern(folder: str) -> str:
    """LIKE pattern for ``folder`` and everything below it; ``\\`` is the LIKE escape."""
    escaped = folder.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return escaped + "\\\\%"


def scope_sql(scope: MatchScope) -> tuple[str, tuple[object, ...]]:
    """AND-ed clauses for ``scope`` and their parameters, with a leading space when present."""
    clauses: list[str] = []
    params: list[object] = []
    if scope.folder is not None:
        clauses.append("files.path LIKE ? ESCAPE '\\'")
        params.append(folder_pattern(scope.folder))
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
