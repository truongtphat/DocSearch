"""Read one stored page of a file by its index id, for the agent tools (M12-T02).

Only the index is read: the original file is never opened. The connection is closed after
every call, also when the page is missing.
"""

from __future__ import annotations

from collections.abc import Callable

from docsearch.common.errors import DocSearchError
from docsearch.domain.models import PageText
from docsearch.index.db import IndexConnection
from docsearch.index.repositories import FileRepository, PageRepository
from docsearch.services.indexing import open_default_index


class PageNotFoundError(DocSearchError):
    """The index holds no page with this number for this document id."""


class PageTextService:
    """Reads stored page text. Each call opens its own connection."""

    def __init__(self, *, connect: Callable[[], IndexConnection] = open_default_index) -> None:
        self._connect = connect

    def read_page(self, file_id: int, number: int) -> PageText:
        """The stored text of page ``number`` of the file ``file_id``.

        Raises :class:`PageNotFoundError` when the file or the page is not in the index.
        """
        conn = self._connect()
        try:
            return _read(conn, file_id, number)
        finally:
            conn.close()


def _read(conn: IndexConnection, file_id: int, number: int) -> PageText:
    file = FileRepository(conn).get_by_id(file_id)
    pages = PageRepository(conn)
    page = None if file is None else pages.get_page(file_id, number)
    if file is None or page is None:
        raise PageNotFoundError(f"no document {file_id} page {number} in the index")
    return PageText(
        file_id=file_id,
        file_path=file.path,
        kind=file.kind,
        number=page.number,
        page_count=pages.count_pages(file_id),
        text=page.text_original,
        source=page.source,
        ocr_confidence=page.ocr_confidence,
        file_mtime_ns=file.mtime_ns,
    )
