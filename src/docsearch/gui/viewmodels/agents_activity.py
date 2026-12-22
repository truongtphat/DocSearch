"""One page of the recent tool calls for the AI agents section (M14-T17). No Qt.

Ten rows a page, like the problem list, so the table never needs its own scroll bar. The calls
come newest first from the service; this module only cuts them into pages.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from docsearch.domain.agent import AgentCall

ACTIVITY_PAGE_SIZE: Final = 10


@dataclass(frozen=True, slots=True)
class ActivityPage:
    """One page of calls.

    Attributes:
        rows: The calls on this page, newest first (at most the page size).
        page: Zero-based number of this page, clamped to the pages that exist.
        page_count: Pages that exist; at least 1, so an empty list shows "page 1 of 1".
    """

    rows: tuple[AgentCall, ...]
    page: int
    page_count: int


def activity_page(calls: tuple[AgentCall, ...], index: int) -> ActivityPage:
    """The page ``index`` (zero-based) of ``calls``; an index out of range is clamped."""
    page_count = max(1, -(-len(calls) // ACTIVITY_PAGE_SIZE))
    page = min(max(index, 0), page_count - 1)
    start = page * ACTIVITY_PAGE_SIZE
    return ActivityPage(calls[start : start + ACTIVITY_PAGE_SIZE], page, page_count)
