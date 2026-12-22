"""The time of the last full check of each watched folder (M14-T14, ``roots.last_seen``).

Only a folder that was checked to the end is stamped: the indexing service calls
:func:`mark_root_checked` after the last event of the folder, never when it was offline or the
pass raised. The column already exists in the schema; no migration is needed.
"""

from __future__ import annotations

from datetime import datetime

from docsearch.index.codec import to_db_time
from docsearch.index.db import IndexConnection


def mark_root_checked(conn: IndexConnection, root_id: int, when: datetime) -> None:
    """Store ``when`` (timezone-aware) as the last full check of the root ``root_id``."""
    conn.execute("UPDATE roots SET last_seen = ? WHERE id = ?", (to_db_time(when), root_id))
