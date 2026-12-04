"""SQL for the page preview (M5-T04): the search form of every page of one file.

Only this module runs preview SQL (architecture section 1). It returns the stored search form of
each page, which is what the search matched, so a preview lists exactly the pages a search would
find in the same file. Document text is returned to the caller and never logged here.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.index.db import IndexConnection

_PAGE_FORMS_SQL = (
    "SELECT pages.number, pages.text_search FROM pages "
    "JOIN files ON files.id = pages.file_id WHERE files.path = ? ORDER BY pages.number"
)


def page_search_forms(conn: IndexConnection, path: Path) -> tuple[tuple[int, str], ...]:
    """``(page number, search form)`` of each stored page of the file at ``path``, in page order.

    An empty tuple when the file is not in the index (or has no pages yet).
    """
    rows = conn.execute(_PAGE_FORMS_SQL, (str(path),)).fetchall()
    return tuple((int(row[0]), str(row[1])) for row in rows)
