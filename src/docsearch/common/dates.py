"""Calendar-day helpers shared by the interfaces and the agent tools (M12-T02).

Moved here from ``cli/commands/search_print.py`` so that no copy remains in ``cli``.
"""

from __future__ import annotations

from datetime import date, datetime

_NS_PER_SECOND = 1_000_000_000  # the same unit as ``files.mtime_ns`` (see search/engine.py)


def local_date(mtime_ns: int) -> date:
    """Local calendar day of a file's modified time (moved here from search_browse, M11-T06)."""
    return datetime.fromtimestamp(mtime_ns // _NS_PER_SECOND).date()
