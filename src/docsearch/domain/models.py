"""Immutable domain objects shared by every layer.

All objects are frozen dataclasses with ``slots=True``. Their ``__post_init__`` methods only
validate; they never assign fields (a frozen slotted dataclass cannot be assigned there).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, RunKind, TextSource


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    """One unit (page, section or sheet) of text produced by an extractor.

    Attributes:
        number: 1-based page, section or sheet number. Must be >= 1.
        text: NFC text of the unit. ``None`` only when ``needs_ocr`` is true and nothing
            could be extracted from the text layer.
        source: Whether the text came from the text layer or from OCR.
        needs_ocr: True when the unit has no usable text layer and should go to OCR.
        legacy_font: True when the text was decoded from a legacy font encoding (VNI, TCVN3).
    """

    number: int
    text: str | None
    source: TextSource
    needs_ocr: bool = False
    legacy_font: bool = False

    def __post_init__(self) -> None:
        if self.number < 1:
            raise ValueError(f"page number must be >= 1, got {self.number}")
        if self.text is None and not self.needs_ocr:
            raise ValueError("text may be None only when needs_ocr is True")


@dataclass(frozen=True, slots=True)
class FileRecord:
    """A user file as known to the index.

    Attributes:
        path: Absolute path of the original file (never opened for writing).
        size: Size in bytes at the last scan.
        mtime_ns: Modification time in nanoseconds at the last scan.
        kind: File kind decided by sniffing.
        state: Current indexing state.
        hash: Streaming BLAKE2b hash of the content, when computed.
        page_count: Number of pages/sections/sheets, when known.
        id: Database id; ``None`` before the record is inserted.
    """

    path: Path
    size: int
    mtime_ns: int
    kind: FileKind
    state: FileState = FileState.PENDING
    hash: str | None = None
    page_count: int | None = None
    id: int | None = None


@dataclass(frozen=True, slots=True)
class SearchHit:
    """One search result: a unit of one file with a highlighted snippet.

    Attributes:
        file_path: Path of the matching file.
        kind: File kind of the matching file.
        unit_label: "page", "section" or "sheet".
        unit_number: 1-based number of the matching unit.
        snippet: Original text of the snippet, with accents.
        highlights: ``(start, end)`` offsets into ``snippet``; each must satisfy
            ``0 <= start < end <= len(snippet)``.
        source: Whether the matching text came from the text layer or OCR.
        ocr_confidence: Mean OCR confidence in 0..1, or ``None`` for text-layer hits.
        score: Ranking score; higher is better.
    """

    file_path: Path
    kind: FileKind
    unit_label: str
    unit_number: int
    snippet: str
    highlights: tuple[tuple[int, int], ...]
    source: TextSource
    ocr_confidence: float | None
    score: float

    def __post_init__(self) -> None:
        for start, end in self.highlights:
            if not 0 <= start < end <= len(self.snippet):
                raise ValueError(
                    f"highlight ({start}, {end}) is outside snippet of length {len(self.snippet)}"
                )


@dataclass(frozen=True, slots=True)
class RunSummary:
    """Counters of one indexing run. Stored in the ``runs`` table.

    Attributes:
        kind: Why the run started.
        started: Start time.
        finished: End time, ``None`` while the run is in progress.
        new: Files indexed for the first time.
        changed: Files re-indexed because their content changed.
        touched: Files whose metadata changed but content did not.
        deleted: Files removed from the index.
        moved: Files recognised as moved (text reused).
        failed: Files recorded as failures.
    """

    kind: RunKind
    started: datetime
    finished: datetime | None = None
    new: int = 0
    changed: int = 0
    touched: int = 0
    deleted: int = 0
    moved: int = 0
    failed: int = 0
