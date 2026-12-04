"""Files of the searchable copies (M3-T09): where they live, staging of OCR'd pages, assembly.

Layout under the data folder::

    copies/<hash[:2]>/<hash>.pdf      the searchable copy of the content with this hash
    copies/staging/<file id>/<page>.pdf  one-page OCR'd PDFs, waiting for their file to finish

Copies are named by content hash only, never by file name (privacy). ``CopyStore`` does file
work only; it never reads the index. Pass 2 hands it each OCR'd page as it arrives
(``stage_page``) and calls ``assemble`` when the file has finished, so no page list is held
in memory. The source document is only read.
"""

from __future__ import annotations

import contextlib
import shutil
from collections.abc import Callable, Iterator
from pathlib import Path

from docsearch.common.fs import to_os_path
from docsearch.domain.models import FileRecord
from docsearch.ocr.searchable_copy import TMP_SUFFIX, CopyError, build_searchable_copy

COPIES_DIR = "copies"
STAGING_DIR = "staging"
PAGE_SUFFIX = ".pdf"
HASH_PREFIX_LENGTH = 2


class CopyStore:
    """Paths and file operations for the searchable copies under the folder ``root()``.

    ``root`` is called when a path is needed, so building the store does no I/O.
    """

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    @property
    def folder(self) -> Path:
        """The folder that holds the copies (it may not exist yet)."""
        return self._root() / COPIES_DIR

    def copy_path(self, content_hash: str) -> Path:
        """Where the copy of the content with ``content_hash`` is stored."""
        return self.folder / content_hash[:HASH_PREFIX_LENGTH] / f"{content_hash}{PAGE_SUFFIX}"

    def stage_page(self, file_id: int, page: int, pdf_bytes: bytes) -> None:
        """Keep the one-page OCR'd PDF of ``page`` until its file is assembled."""
        folder = self._staging_folder(file_id)
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / f"{page}{PAGE_SUFFIX}"
        tmp = target.with_suffix(TMP_SUFFIX)
        tmp.write_bytes(pdf_bytes)
        tmp.replace(target)

    def assemble(self, record: FileRecord) -> None:
        """Build the copy of ``record`` from its staged pages and the source; drop the staging.

        Raises ``CopyError`` when the copy cannot be made; the staging is dropped either way.
        """
        if record.id is None or record.hash is None:
            raise CopyError("the file has no database id or content hash")
        dest = self.copy_path(record.hash)
        try:
            dest.parent.mkdir(parents=True, exist_ok=True)
            build_searchable_copy(
                Path(to_os_path(record.path)), self._staged_pages(record.id), dest
            )
        finally:
            shutil.rmtree(self._staging_folder(record.id), ignore_errors=True)

    def remove(self, content_hash: str) -> bool:
        """Delete the copy with ``content_hash``; True when a file was deleted."""
        target = self.copy_path(content_hash)
        try:
            target.unlink()
        except FileNotFoundError:
            return False
        return True

    def iter_copy_hashes(self) -> Iterator[str]:
        """The content hash of every copy file on disk (streamed, in folder order)."""
        if not self.folder.is_dir():
            return
        for folder in self.folder.iterdir():
            if not _is_hash_folder(folder):
                continue
            for entry in folder.iterdir():
                if entry.suffix == PAGE_SUFFIX:
                    yield entry.stem

    def clear_staging(self) -> None:
        """Drop every staged page (left over from a run that did not finish)."""
        shutil.rmtree(self.folder / STAGING_DIR, ignore_errors=True)

    def _staging_folder(self, file_id: int) -> Path:
        return self.folder / STAGING_DIR / str(file_id)

    def _staged_pages(self, file_id: int) -> dict[int, Path]:
        folder = self._staging_folder(file_id)
        pages: dict[int, Path] = {}
        if not folder.is_dir():
            return pages
        for entry in folder.iterdir():
            with contextlib.suppress(ValueError):
                if entry.suffix == PAGE_SUFFIX:
                    pages[int(entry.stem)] = entry
        return pages


def _is_hash_folder(path: Path) -> bool:
    return path.is_dir() and len(path.name) == HASH_PREFIX_LENGTH
