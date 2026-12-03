"""Extractor protocol and registry: file-type plugins that turn a document into text units.

An extractor turns one file into a stream of ``ExtractedPage`` objects (pages, sections or
sheets). The registry picks the extractor for a file from its *sniffed* ``FileKind``, never
from its extension. Extractors are passed to the registry by constructor injection, so there
is no global state and tests can register fakes.

A file whose sniffed kind has no extractor that accepts it raises ``UnsupportedFileError``;
the service maps that error to ``FailureReason.UNSUPPORTED`` at the boundary.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Protocol

from docsearch.common.errors import DocSearchError, UnsupportedFileError
from docsearch.domain.enums import FileKind
from docsearch.domain.models import ExtractedPage

UNIT_LABELS: frozenset[str] = frozenset({"page", "section", "sheet"})


class ExtractorRegistryError(DocSearchError):
    """An extractor is invalid for the registry (bad kind, unit label or missing method)."""


class Extractor(Protocol):
    """A file-type plugin. Implementations live in ``extractors/<format>.py``.

    Attributes:
        kind: The sniffed file kind this extractor reads (never ``FileKind.UNKNOWN``).
        unit_label: What one unit is called: ``"page"``, ``"section"`` or ``"sheet"``.
    """

    kind: FileKind
    unit_label: str

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        """Return True when this extractor can read ``path`` whose sniffed kind is ``sniffed``."""
        ...

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        """Yield the units of the file one at a time, in unit order. Never load them all."""
        ...


def check_extractor(extractor: Extractor) -> None:
    """Raise ``ExtractorRegistryError`` when an extractor does not satisfy the protocol."""
    kind = getattr(extractor, "kind", None)
    if not isinstance(kind, FileKind) or kind is FileKind.UNKNOWN:
        raise ExtractorRegistryError("extractor kind must be a supported FileKind")
    label = getattr(extractor, "unit_label", None)
    if label not in UNIT_LABELS:
        raise ExtractorRegistryError(f"unit_label must be one of {sorted(UNIT_LABELS)}")
    for method in ("can_handle", "iter_pages"):
        if not callable(getattr(extractor, method, None)):
            raise ExtractorRegistryError(f"extractor has no callable {method}")


class ExtractorRegistry:
    """Extractors grouped by kind. Several may share a kind; the first accepting one wins."""

    def __init__(self, extractors: Iterable[Extractor] = ()) -> None:
        self._by_kind: dict[FileKind, list[Extractor]] = {}
        for extractor in extractors:
            self.register(extractor)

    def register(self, extractor: Extractor) -> None:
        """Add an extractor. Raises ``ExtractorRegistryError`` if it breaks the protocol."""
        check_extractor(extractor)
        self._by_kind.setdefault(extractor.kind, []).append(extractor)

    def kinds(self) -> tuple[FileKind, ...]:
        """File kinds that have at least one extractor, in registration order."""
        return tuple(self._by_kind)

    def resolve(self, path: Path, sniffed: FileKind) -> Extractor:
        """Return the first extractor for ``sniffed`` that accepts ``path``.

        Does not open the file. Raises ``UnsupportedFileError`` when the kind is unknown or
        no registered extractor accepts the file.
        """
        for extractor in self._by_kind.get(sniffed, ()):
            if extractor.can_handle(path, sniffed):
                return extractor
        raise UnsupportedFileError(f"no extractor for file kind {sniffed.value!r}", path=path)
