"""One read of the index on a fresh connection, shared by the list services (M13-T08, M15-T09).

Every read opens its own connection and closes it, even when the action raises. When no index
file exists the read gives ``empty`` without opening anything. Nothing here logs.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.index.db import IndexConnection
from docsearch.index.unit_of_work import UnitOfWork


def read_index[T](
    connect: Callable[[], IndexConnection],
    index_exists: Callable[[], bool],
    action: Callable[[UnitOfWork], T],
    empty: T,
) -> T:
    """Run ``action`` on a fresh connection; ``empty`` when no index file exists yet."""
    if not index_exists():
        return empty
    conn = connect()
    try:
        return action(UnitOfWork(conn))
    finally:
        conn.close()
