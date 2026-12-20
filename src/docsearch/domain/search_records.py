"""Records of a search: match scopes, fuzzy terms, page matches and file groups (M14-T07 split).

Moved out of ``domain/models.py`` so that the module stays small. ``models.py`` re-exports every
name, so existing imports keep working. Frozen data, validated in ``__post_init__``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.search_hit import SearchHit

MAX_HITS_PER_FILE = 20
"""Most hits kept for one file in a grouped search (M8-T11). The rest are counted, not kept."""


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
