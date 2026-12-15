"""Immutable domain objects shared by every layer.

All objects are frozen dataclasses with ``slots=True``. Their ``__post_init__`` methods only
validate; they never assign fields (a frozen slotted dataclass cannot be assigned there).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind, TextSource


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
        needs_ocr: True when the file is still waiting for OCR, so the text may be incomplete
            (the GUI shows "Not fully read yet", M5-T03).
        file_mtime_ns: Modified time of the file in nanoseconds, as ``files.mtime_ns`` (M11-T06).
            0 when not read from the index.
        file_id: Index id of the file (M12-T02); 0 when not read from the index.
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
    needs_ocr: bool = False
    file_mtime_ns: int = 0
    file_id: int = 0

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


@dataclass(frozen=True, slots=True)
class PageRecord:
    """One stored unit of text of a file, as kept in the ``pages`` table.

    Attributes:
        number: 1-based page, section or sheet number. Must be >= 1.
        text_original: NFC text with accents, shown in snippets.
        text_search: Offset-preserving normalized text used for search (D-004). Must have
            exactly the same length as ``text_original``.
        source: Whether the text came from the text layer or from OCR.
        extra_tokens: Canonical finance tokens (amounts, dates, codes), space separated.
        ocr_confidence: Mean OCR confidence in 0..1, or ``None`` for text-layer pages.
        id: Database id; ``None`` before the record is stored.
    """

    number: int
    text_original: str
    text_search: str
    source: TextSource
    extra_tokens: str = ""
    ocr_confidence: float | None = None
    id: int | None = None

    def __post_init__(self) -> None:
        if self.number < 1:
            raise ValueError(f"page number must be >= 1, got {self.number}")
        if len(self.text_search) != len(self.text_original):
            raise ValueError("text_search must have the same length as text_original")
        if self.ocr_confidence is not None and not 0.0 <= self.ocr_confidence <= 1.0:
            raise ValueError(f"ocr_confidence must be in 0..1, got {self.ocr_confidence}")


@dataclass(frozen=True, slots=True)
class RemovedFileRecord:
    """Text kept from a removed file so that a moved copy can reuse it (``removed_files``).

    Attributes:
        hash: Content hash of the removed file.
        pages: Pages of the removed file, in page order.
        removed_at: Time the file was removed; timezone-aware.
        id: Database id; ``None`` before the record is stored.
    """

    hash: str
    pages: tuple[PageRecord, ...]
    removed_at: datetime
    id: int | None = None


@dataclass(frozen=True, slots=True)
class FailureRecord:
    """A path that could not be indexed (``failures``).

    Attributes:
        path: Absolute path of the failed file.
        reason: Stable failure code.
        first_seen: First time this path failed; timezone-aware.
        last_seen: Most recent failure; timezone-aware.
        detail: Short, document-free technical detail, or ``None``.
        retry_count: Number of repeated failures after the first one.
        file_id: Id of the file row, when one exists.
    """

    path: Path
    reason: FailureReason
    first_seen: datetime
    last_seen: datetime
    detail: str | None = None
    retry_count: int = 0
    file_id: int | None = None


@dataclass(frozen=True, slots=True)
class MatchScope:
    """File filters of one search, as plain values (M2-T10). The database layer turns them into SQL.

    Attributes:
        folder: Windows folder (backslash separated, no trailing separator). Matches that folder
            and everything below it. ``None`` means every folder.
        kinds: File kinds to include. Empty means every kind.
        modified_from_ns: Lower bound of ``files.mtime_ns`` (inclusive), or ``None``.
        modified_to_ns: Upper bound of ``files.mtime_ns`` (exclusive), or ``None``.
    """

    folder: str | None = None
    kinds: tuple[str, ...] = ()
    modified_from_ns: int | None = None
    modified_to_ns: int | None = None


@dataclass(frozen=True, slots=True)
class FuzzyTerm:
    """One query term for fuzzy search, as FTS MATCH texts and the plain word (M3-T10).

    Attributes:
        exact: MATCH text of the term as an exact search (``pages_fts``).
        word: The normalised word checked by edit distance. Empty when the term has no fuzzy form
            (a phrase, or a word shorter than four letters).
        candidates: MATCH texts of the trigrams that find candidate pages in ``pages_tri``. Empty
            exactly when ``word`` is empty.
    """

    exact: str
    word: str = ""
    candidates: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class FuzzyCandidate:
    """A page that may match a fuzzy query, read from the index (M3-T10).

    Attributes:
        page_id: Database id of the page.
        text_search: Search form of the page, used to check edit distances.
        exact: For each query term, whether the page matches it exactly.
    """

    page_id: int
    text_search: str
    exact: tuple[bool, ...]


@dataclass(frozen=True, slots=True)
class PageMatch:
    """A stored page that matched a search, before its snippet is built (M2-T10).

    Attributes:
        file_path: Path of the file that holds the page.
        kind: File kind of that file.
        number: 1-based page, section or sheet number.
        text_original: NFC text of the page, with accents.
        text_search: Offset-preserving search form of the page (same length as the original).
        source: Whether the text came from the text layer or from OCR.
        ocr_confidence: Mean OCR confidence in 0..1, or ``None`` for text-layer pages.
        score: Relevance; higher is better.
        file_state: Indexing state of the file that holds the page (M5-T03).
        file_mtime_ns: Modified time of the file in nanoseconds (M11-T06). 0 when not read
            from the index.
        file_id: Index id of the file (M12-T02). 0 when not read from the index.
    """

    file_path: Path
    kind: FileKind
    number: int
    text_original: str
    text_search: str
    source: TextSource
    ocr_confidence: float | None
    score: float
    file_state: FileState = FileState.COMPLETE
    file_mtime_ns: int = 0
    file_id: int = 0


@dataclass(frozen=True, slots=True)
class PageText:
    """One stored page of a file, read by file id and number (M12-T02).

    Attributes:
        file_id: Index id of the file.
        file_path: Absolute path of the original file.
        kind: File kind of the file.
        number: 1-based page, section or sheet number.
        page_count: Pages, sections or sheets the file has in the index.
        text: NFC text of the page, with accents.
        source: Whether the text came from the text layer or from OCR.
        ocr_confidence: Mean OCR confidence in 0..1, or ``None`` for text-layer pages.
        file_mtime_ns: Modified time of the file in nanoseconds.
    """

    file_id: int
    file_path: Path
    kind: FileKind
    number: int
    page_count: int
    text: str
    source: TextSource
    ocr_confidence: float | None
    file_mtime_ns: int


MAX_HITS_PER_FILE = 20
"""Most hits kept for one file in a grouped search (M8-T11). The rest are counted, not kept."""


@dataclass(frozen=True, slots=True)
class FileRank:
    """One file with matching pages, as ranked by the file-level search query (M8-T11).

    Attributes:
        file_id: Database id of the file.
        best_rank: Lowest ``bm25`` rank of its matching pages (lower is better in SQLite).
        hit_count: Number of matching pages of the file.
        units: Numbers of the matching pages, ascending.
    """

    file_id: int
    best_rank: float
    hit_count: int
    units: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class FileGroup:
    """All matches of one file in a grouped search (M8-T11).

    Attributes:
        file_path: Path of the file.
        kind: File kind of the file.
        needs_ocr: True when the file is still waiting for OCR (see ``SearchHit.needs_ocr``).
        hit_count: Number of matching units of the file (all of them, not only the kept hits).
        units: Numbers of all matching units, ascending.
        best: The best-ranked hit of the file; one of ``hits``.
        hits: Up to ``MAX_HITS_PER_FILE`` hits, in ascending unit order; contains ``best``.
        score: Score of ``best``; higher is better.
    """

    file_path: Path
    kind: FileKind
    needs_ocr: bool
    hit_count: int
    units: tuple[int, ...]
    best: SearchHit
    hits: tuple[SearchHit, ...]
    score: float

    def __post_init__(self) -> None:
        if not self.hit_count == len(self.units) >= len(self.hits) >= 1:
            raise ValueError("hit_count must equal len(units), and units must cover hits")
        if len(self.hits) > MAX_HITS_PER_FILE:
            raise ValueError(f"a group keeps at most {MAX_HITS_PER_FILE} hits")
        if self.best not in self.hits:
            raise ValueError("best must be one of hits")


@dataclass(frozen=True, slots=True)
class CorpusCounts:
    """How much the index holds, for the "searched N files, N pages" line.

    Attributes:
        files: Files in the index that are not failures.
        pages: Pages, sections and sheets stored for those files.
    """

    files: int
    pages: int


@dataclass(frozen=True, slots=True)
class OcrJob:
    """One page claimed from the OCR job queue.

    Attributes:
        file_id: Database id of the file the page belongs to.
        page: 1-based page number.
        attempts: Claim count including this claim; doubles as the lease fence.
        priority: Queue priority the job was enqueued with (lower is earlier).
    """

    file_id: int
    page: int
    attempts: int
    priority: int


@dataclass(frozen=True, slots=True)
class JobCounts:
    """Number of OCR jobs in each queue state."""

    pending: int
    running: int
    done: int
    failed: int
