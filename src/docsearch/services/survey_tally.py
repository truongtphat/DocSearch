"""Counting helpers for the survey service (M1-T07): per-file counts and running totals.

Everything here is bounded in memory: counters, two top-N heaps, and one ``PdfScan`` at a
time. The survey service (``survey.py``) turns a ``Tally`` into a ``SurveyReport``.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, PageKind
from docsearch.extractors.pdf_classify import ClassifiedPage
from docsearch.scanning.walker import WalkEntry
from docsearch.text.languages.vi.legacy_fonts import is_legacy_suspect

TOP_N = 10


@dataclass(frozen=True, slots=True)
class FileFact:
    """One file in a top-N list. ``pages`` is None for files without a page count."""

    path: Path
    size: int
    pages: int | None


@dataclass(slots=True)
class PdfScan:
    """Page counts of one PDF, built one page at a time. Holds no page text."""

    pages: int = 0
    text: int = 0
    scanned: int = 0
    mixed: int = 0
    legacy: bool = False

    def add(self, page: ClassifiedPage) -> None:
        self.pages += 1
        kind = page.classification.kind
        if kind is PageKind.TEXT:
            self.text += 1
        elif kind is PageKind.SCANNED:
            self.scanned += 1
        elif kind is PageKind.MIXED:
            self.mixed += 1
        if not self.legacy:
            self.legacy = is_legacy_suspect(page.text, page.classification.font_names)

    @property
    def has_scanned(self) -> bool:
        return self.scanned + self.mixed > 0


@dataclass(frozen=True, slots=True)
class Outcome:
    """What happened to one candidate file: a good kind or a failure, plus PDF counts."""

    kind: FileKind
    failure: FailureReason | None = None
    reclassified: bool = False
    scan: PdfScan | None = None


class _Ranked:
    """Heap item for a top-N list. The heap minimum is the entry to evict.

    Larger ``value`` ranks higher; for equal values the smaller path ranks higher, which
    matches the output order.
    """

    __slots__ = ("fact", "path", "value")

    def __init__(self, value: int, path: str, fact: FileFact) -> None:
        self.value = value
        self.path = path
        self.fact = fact

    def __lt__(self, other: _Ranked) -> bool:
        if self.value != other.value:
            return self.value < other.value
        return self.path > other.path


class TopN:
    """Keeps the ``limit`` best files by value in O(limit) memory."""

    def __init__(self, limit: int) -> None:
        self._limit = limit
        self._heap: list[_Ranked] = []

    def offer(self, value: int, fact: FileFact) -> None:
        item = _Ranked(value, fact.path.as_posix(), fact)
        if len(self._heap) < self._limit:
            heapq.heappush(self._heap, item)
        elif self._heap[0] < item:
            heapq.heapreplace(self._heap, item)

    def ranked(self) -> tuple[FileFact, ...]:
        ordered = sorted(self._heap, key=lambda item: (-item.value, item.path))
        return tuple(item.fact for item in ordered)


def depth_below(path: Path, root: Path) -> int:
    """Number of path parts below ``root`` (the whole path when it is not under root)."""
    try:
        return len(path.relative_to(root).parts)
    except ValueError:
        return len(path.parts)


def bump(counts: dict[str, int], key: str) -> None:
    counts[key] = counts.get(key, 0) + 1


@dataclass(slots=True)
class Tally:
    """Running totals for one survey run. Created once per ``run`` call."""

    files_seen: int = 0
    files_ok: int = 0
    files_failed: int = 0
    walk_errors: int = 0
    files_by_kind: dict[str, int] = field(default_factory=dict)
    failures: dict[str, int] = field(default_factory=dict)
    total_bytes: int = 0
    pdf_pages: int = 0
    pages_text: int = 0
    pages_scanned: int = 0
    pages_mixed: int = 0
    files_with_scanned_pages: int = 0
    legacy_font_files: int = 0
    reclassified_files: int = 0
    deepest_path: Path | None = None
    deepest_depth: int = 0
    longest_path_len: int = 0
    offline_roots: list[Path] = field(default_factory=list)
    largest: TopN = field(default_factory=lambda: TopN(TOP_N))
    most_pages: TopN = field(default_factory=lambda: TopN(TOP_N))

    def see(self, entry: WalkEntry, root: Path, kind: FileKind) -> None:
        self.files_seen += 1
        self.total_bytes += entry.size
        bump(self.files_by_kind, kind.value)
        depth = depth_below(entry.path, root)
        if depth > self.deepest_depth:
            self.deepest_path = entry.path
            self.deepest_depth = depth
        self.longest_path_len = max(self.longest_path_len, len(str(entry.path)))

    def fail(self, reason: FailureReason) -> None:
        self.files_failed += 1
        bump(self.failures, reason.value)

    def walk_error(self, reason: FailureReason) -> None:
        self.walk_errors += 1
        self.fail(reason)

    def succeed(self, entry: WalkEntry, outcome: Outcome) -> None:
        self.files_ok += 1
        if outcome.reclassified:
            self.reclassified_files += 1
        scan = outcome.scan
        fact = FileFact(entry.path, entry.size, None if scan is None else scan.pages)
        if scan is not None:
            self._add_scan(scan)
            self.most_pages.offer(scan.pages, fact)
        self.largest.offer(entry.size, fact)

    def _add_scan(self, scan: PdfScan) -> None:
        self.pdf_pages += scan.pages
        self.pages_text += scan.text
        self.pages_scanned += scan.scanned
        self.pages_mixed += scan.mixed
        if scan.has_scanned:
            self.files_with_scanned_pages += 1
        if scan.legacy:
            self.legacy_font_files += 1
