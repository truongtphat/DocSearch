"""Opening service: remember the last search results and open hit N (M2-T11).

``remember`` is called after each search with the hits of the page shown. ``open_result`` reads
the cache, checks that the file still exists and hands it to the platform opener. A missing
file is reported as :class:`FileMovedError` so the user is told to run ``docsearch index``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.domain.models import SearchHit
from docsearch.domain.search_spec import BrowsedFile
from docsearch.platform.opener import VIEWER_EXPLORER, FileOpener
from docsearch.search.results_cache import (
    CachedHit,
    find_hit,
    load_results,
    results_cache_path,
    save_results,
)

MOVED_MESSAGE = "moved or deleted - run docsearch index"


class FileMovedError(DocSearchError):
    """The file of a remembered hit is no longer where the index says it is."""


@dataclass(frozen=True, slots=True)
class OpenedFile:
    """What was opened: the file, the page asked for and the viewer that was used."""

    path: Path
    page: int
    viewer: str


class OpenService:
    """Keeps the last results and opens them. Every collaborator is injected."""

    def __init__(
        self,
        *,
        opener: FileOpener,
        cache_path: Callable[[], Path] = results_cache_path,
    ) -> None:
        self._opener = opener
        self._cache_path = cache_path

    def remember(self, hits: Sequence[SearchHit], *, first_number: int) -> None:
        """Save the hits of the page on screen; the first one has rank ``first_number``."""
        cached = tuple(
            CachedHit(number=first_number + offset, path=hit.file_path, page=hit.unit_number)
            for offset, hit in enumerate(hits)
        )
        save_results(self._cache_path(), cached)

    def remember_files(self, files: Sequence[BrowsedFile], *, first_number: int) -> None:
        """Save the files of a browse page; each one opens at page 1 (M11-T04).

        Like :meth:`remember`, this replaces the cache: the cache holds only the page last shown.
        """
        cached = tuple(
            CachedHit(number=first_number + offset, path=file.path, page=1)
            for offset, file in enumerate(files)
        )
        save_results(self._cache_path(), cached)

    def open_result(self, number: int, *, in_folder: bool = False) -> OpenedFile:
        """Open hit ``number`` of the last search, or select its file in Explorer.

        Raises :class:`ResultsCacheError` when there is no such result and
        :class:`FileMovedError` when the file is gone.
        """
        hit = find_hit(load_results(self._cache_path()), number)
        return self.open_file(hit.path, hit.page, in_folder=in_folder)

    def open_file(self, path: Path, page: int, *, in_folder: bool = False) -> OpenedFile:
        """Open ``path`` at ``page`` (or select it in Explorer) without the results cache.

        The desktop app uses this for the hit it shows. Raises :class:`FileMovedError` when the
        file is gone.
        """
        self.require_file(path)
        if in_folder:
            self._opener.show_in_folder(path)
            return OpenedFile(path=path, page=page, viewer=VIEWER_EXPLORER)
        viewer = self._opener.open_at_page(path, page)
        return OpenedFile(path=path, page=page, viewer=viewer)

    def open_folder(self, path: Path) -> None:
        """Open the watched folder ``path`` in Explorer (M14-T14).

        Raises :class:`FileMovedError` when the folder is gone or is not a folder.
        """
        if not path.is_dir():
            raise FileMovedError(MOVED_MESSAGE, path=path)
        self._opener.open_folder(path)

    def read_text(self, path: Path) -> str:
        """The UTF-8 text of ``path``, for a file the app shows itself (the user guide).

        Raises :class:`FileMovedError` when the file is gone and ``OSError`` when it cannot be read.
        """
        self.require_file(path)
        return path.read_text(encoding="utf-8")

    def require_file(self, path: Path) -> None:
        """Raise :class:`FileMovedError` unless ``path`` is still a file."""
        if not path.is_file():
            raise FileMovedError(MOVED_MESSAGE, path=path)
