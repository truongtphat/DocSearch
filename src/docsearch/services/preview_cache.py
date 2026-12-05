"""Cache of Word PDF renderings for the original-layout preview (M8-T13).

Layout under the cache folder (``<data folder>/preview-cache``)::

    <hash[:2]>/<hash>.pdf    the PDF rendering of one original
    <hash[:2]>/<hash>.json   {"size": int, "mtime_ns": int} of the original when rendered

``hash`` is the SHA-256 of the normalized path of the original. Names never contain the
file name (privacy). An entry is valid only while the original's size and modified time are
unchanged. The cache never writes next to an original; it only creates, moves and removes
its own files. ``evict`` keeps the total size of the PDFs under ``max_bytes`` by removing the
least recently used pairs (the PDF's modified time is set on every use).
"""

from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import json
import os
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.fs import to_os_path

CACHE_FOLDER = "preview-cache"
MAX_CACHE_BYTES = 500 * 1024**2
STRAY_TMP_AGE_SECONDS = 3600.0
HASH_PREFIX_LENGTH = 2
PDF_SUFFIX = ".pdf"
META_SUFFIX = ".json"
TMP_PATTERN = "*.tmp-*"

Stamp = tuple[int, int]  # (size, mtime_ns) of the original


@dataclass(frozen=True, slots=True)
class _PdfEntry:
    """One cached PDF, as seen by the eviction scan. Only these three values are kept."""

    path: Path
    size: int
    mtime: float


def _key(path: Path) -> str:
    # abspath, not resolve: the key must not change when a folder is reached by a link.
    normalized = os.path.normcase(os.path.abspath(path))  # noqa: PTH100 - see comment above
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def _stat_stamp(path: Path) -> Stamp:
    """Size and modified time of the original. Raises ``OSError`` when it cannot be read."""
    # os.stat accepts the extended long-path string from to_os_path; Path.stat does not.
    info = os.stat(to_os_path(path))  # noqa: PTH116 - long-path form, see comment above
    return (info.st_size, info.st_mtime_ns)


def _read_stamp(meta: Path) -> Stamp | None:
    """The stamp stored in a sidecar, or ``None`` when it is missing or unreadable."""
    try:
        data = json.loads(meta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    size, mtime_ns = data.get("size"), data.get("mtime_ns")
    if type(size) is not int or type(mtime_ns) is not int:
        return None
    return (size, mtime_ns)


def _unlink_quiet(path: Path) -> None:
    with contextlib.suppress(FileNotFoundError):
        path.unlink()


def _write_atomic(target: Path, text: str) -> None:
    tmp = target.with_name(f"{target.name}.tmp-{os.getpid()}")
    try:
        tmp.write_text(text, encoding="utf-8")
        tmp.replace(target)
    except BaseException:
        _unlink_quiet(tmp)
        raise


class PreviewCache:
    """PDF renderings of originals under ``root``. ``clock`` gives the time of a use."""

    def __init__(
        self,
        root: Path,
        *,
        max_bytes: int = MAX_CACHE_BYTES,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._root = root
        self._max_bytes = max_bytes
        self._clock = clock

    def get(self, path: Path) -> Path | None:
        """The cached PDF of ``path`` when it still matches the original; otherwise ``None``.

        A stale or broken entry is deleted. A hit counts as a use (the PDF's time is set now).
        """
        pdf, meta = self._files(path)
        try:
            stamp = _stat_stamp(path)
        except OSError:
            self.forget(path)
            return None
        if pdf.is_file() and meta.is_file() and _read_stamp(meta) == stamp:
            self._touch(pdf)
            return pdf
        self.forget(path)
        return None

    def put(self, path: Path, render: Callable[[Path], None]) -> Path:
        """Render ``path`` into the cache with ``render(tmp)`` and return the cached PDF.

        The original is stat-ed before rendering, so a change made during the render makes the
        entry stale. On any exception the temporary files are removed and the error re-raised.
        """
        stamp = _stat_stamp(path)
        pdf, meta = self._files(path)
        pdf.parent.mkdir(parents=True, exist_ok=True)
        tmp = pdf.with_name(f"{pdf.name}.tmp-{os.getpid()}")
        try:
            render(tmp)
            tmp.replace(pdf)
            self._touch(pdf)
            _write_atomic(meta, json.dumps({"size": stamp[0], "mtime_ns": stamp[1]}))
        except BaseException:
            _unlink_quiet(tmp)
            raise
        self.evict()
        return pdf

    def forget(self, path: Path) -> None:
        """Delete the cached PDF and sidecar of ``path``; missing files are fine."""
        for entry in self._files(path):
            _unlink_quiet(entry)

    def evict(self) -> None:
        """Remove stray temporary files, then the least recently used pairs over the cap."""
        entries = list(self._scan())
        total = sum(entry.size for entry in entries)
        if total <= self._max_bytes:
            return
        for entry in sorted(entries, key=lambda item: item.mtime):
            if total <= self._max_bytes:
                break
            self._remove_pair(entry.path)
            total -= entry.size

    def _files(self, path: Path) -> tuple[Path, Path]:
        digest = _key(path)
        folder = self._root / digest[:HASH_PREFIX_LENGTH]
        return folder / f"{digest}{PDF_SUFFIX}", folder / f"{digest}{META_SUFFIX}"

    def _touch(self, pdf: Path) -> None:
        now = self._clock()
        os.utime(pdf, (now, now))

    def _remove_pair(self, pdf: Path) -> None:
        _unlink_quiet(pdf)
        _unlink_quiet(pdf.with_suffix(META_SUFFIX))

    def _scan(self) -> Iterator[_PdfEntry]:
        """Stream the PDFs under the cache; stray temporary files older than an hour go here."""
        now = self._clock()
        for name, path in self._entries():
            # The indexer process may delete an entry between the listing and the stat.
            try:
                info = path.stat()
            except FileNotFoundError:
                continue
            if fnmatch.fnmatchcase(name, TMP_PATTERN):
                if now - info.st_mtime > STRAY_TMP_AGE_SECONDS:
                    _unlink_quiet(path)
            elif name.endswith(PDF_SUFFIX):
                yield _PdfEntry(path, info.st_size, info.st_mtime)

    def _entries(self) -> Iterator[tuple[str, Path]]:
        """Every file two levels under the root (``<hash[:2]>/<name>``), in folder order."""
        if not self._root.is_dir():
            return
        with os.scandir(self._root) as folders:
            for folder in folders:
                if not (folder.is_dir() and len(folder.name) == HASH_PREFIX_LENGTH):
                    continue
                with os.scandir(folder.path) as files:
                    for item in files:
                        if item.is_file():
                            yield item.name, Path(item.path)
