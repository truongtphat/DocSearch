"""Archive reader protocol and registry (M9-T06, D-073).

A new archive format is a plugin: implement :class:`ArchiveReader` and add it to the list
returned by ``builtin_archive_readers()``. Core code never changes.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Protocol

from docsearch.domain.archives import ArchiveLimits, ArchiveMember
from docsearch.domain.enums import ArchiveKind

# Bytes read from the start of a file to decide whether it is an archive.
HEAD_BYTES = 16


class ArchiveReader(Protocol):
    """Lists and extracts one archive format. Archives are only ever read."""

    @property
    def kind(self) -> ArchiveKind:
        """The format this reader handles."""
        ...

    @property
    def extensions(self) -> frozenset[str]:
        """Lower-case extensions with the dot, for example ``{".zip"}``."""
        ...

    def detect(self, path: Path, head: bytes) -> bool:
        """True when the file is really an archive of this format (``head`` = first bytes)."""
        ...

    def list_members(self, path: Path) -> Iterator[ArchiveMember]:
        """Yield one ``ArchiveMember`` per entry, without extracting anything."""
        ...

    def extract(self, path: Path, dest: Path, limits: ArchiveLimits) -> int:
        """Extract into the existing folder ``dest`` and return the number of files written."""
        ...


class ArchiveRegistry:
    """Ordered collection of archive readers. The first match wins."""

    def __init__(self, readers: Iterable[ArchiveReader] = ()) -> None:
        self._readers: tuple[ArchiveReader, ...] = tuple(readers)

    def readers(self) -> tuple[ArchiveReader, ...]:
        """All registered readers in registration order."""
        return self._readers

    def for_file(self, path: Path, head: bytes) -> ArchiveReader | None:
        """Return the first reader whose extension and magic match, or ``None``."""
        suffix = path.suffix.lower()
        for reader in self._readers:
            if suffix in reader.extensions and reader.detect(path, head):
                return reader
        return None
