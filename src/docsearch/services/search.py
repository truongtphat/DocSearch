"""Search service: parse the search text, run it on ``index.db`` and build the hits (M2-T10).

``SearchService.search`` is the only search API the interfaces use. It opens the index for one
call and closes it again. Each hit carries the file, its page or section label, the source of
the text (text layer or OCR), the OCR confidence when there is one, and a snippet of the
original text with the matched words highlighted. Invalid input raises :class:`QueryError`
before the index is opened.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date

from docsearch.config.settings import Settings
from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import CorpusCounts, PageMatch, SearchHit
from docsearch.index.db import IndexConnection
from docsearch.index.search_queries import SqlMatchStore
from docsearch.search.engine import DEFAULT_PAGE_SIZE, check_paging, run_search
from docsearch.search.fts import build_plan
from docsearch.search.fuzzy import best_page_words
from docsearch.search.query import (
    FilterSpec,
    Query,
    QueryParser,
    SearchMode,
    normalize_folder,
)
from docsearch.services.indexing import open_default_index
from docsearch.text import languages
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.languages.base import LanguagePack
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch.text.snippet import build_snippet, split_terms

# Label shown for one unit of each file kind (extractors declare the same labels).
UNIT_LABELS: dict[FileKind, str] = {
    FileKind.PDF: "page",
    FileKind.DOCX: "section",
    FileKind.DOC: "section",
    FileKind.XLSX: "sheet",
}
# File types a user can pick in a search (CLI ``--type`` and the GUI type filter).
FILE_TYPES: tuple[str, ...] = ("pdf", "docx", "doc")


@dataclass(frozen=True, slots=True)
class SearchResult:
    """One page of hits for a search.

    Attributes:
        hits: Hits on the requested page, best first.
        total: Number of matching pages over all pages.
        page: 1-based page number.
        page_size: Hits per page.
        elapsed: Seconds the search took (database time).
    """

    hits: tuple[SearchHit, ...]
    total: int
    page: int
    page_size: int
    elapsed: float


class SearchService:
    """Search over the index. One instance serves many searches; each opens its own connection."""

    def __init__(
        self,
        settings: Settings,
        *,
        connect: Callable[[], IndexConnection] = open_default_index,
        packs: Sequence[LanguagePack] | None = None,
    ) -> None:
        enabled = languages.builtin_registry().enabled(settings.languages)
        chosen = enabled if packs is None else tuple(packs)
        self._normalizer = Normalizer(chosen)
        self._parser = QueryParser(self._normalizer, FinanceTokenizer(chosen))
        self._connect = connect

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> SearchResult:
        """Run ``text`` as a search. Raises :class:`QueryError` for a bad query or paging."""
        check_paging(page, page_size)
        query = self._parser.parse(text, mode=mode, filters=_with_folder_normalized(filters))
        plan = build_plan(query)
        conn = self._connect()
        try:
            found = run_search(SqlMatchStore(conn), plan, page=page, page_size=page_size)
        finally:
            conn.close()
        words, sequences = split_terms(term.text for term in query.terms)
        hits = tuple(self._hit(match, query, words, sequences) for match in found.matches)
        return SearchResult(
            hits=hits,
            total=found.total,
            page=found.page,
            page_size=found.page_size,
            elapsed=found.elapsed,
        )

    def corpus_counts(self) -> CorpusCounts:
        """How many files and pages the index holds (the "searched N files" line)."""
        conn = self._connect()
        try:
            return SqlMatchStore(conn).corpus_counts()
        finally:
            conn.close()

    def _hit(
        self,
        match: PageMatch,
        query: Query,
        words: frozenset[str],
        sequences: frozenset[tuple[str, ...]],
    ) -> SearchHit:
        hit_words = _highlight_words(match, query, words)
        snippet = build_snippet(
            match.text_original,
            self._search_form(match, query),
            hit_words,
            sequences=sequences,
        )
        is_ocr = match.source is TextSource.OCR
        return SearchHit(
            file_path=match.file_path,
            kind=match.kind,
            unit_label=UNIT_LABELS[match.kind],
            unit_number=match.number,
            snippet=snippet.text,
            highlights=snippet.highlights,
            source=match.source,
            ocr_confidence=match.ocr_confidence if is_ocr else None,
            score=match.score,
            needs_ocr=match.file_state is FileState.OCR_PENDING,
        )

    def _search_form(self, match: PageMatch, query: Query) -> str:
        """The page's text in the same form as the query terms: accents kept for exact search."""
        if query.mode is not SearchMode.EXACT:
            return match.text_search
        return self._normalizer.normalize_for_search(to_nfc(match.text_original), keep_accents=True)


def build_filters(
    folder: str | None = None,
    kinds: Sequence[str] = (),
    modified_from: date | None = None,
    modified_to: date | None = None,
) -> FilterSpec | None:
    """The filters of a search as plain values, or ``None`` when nothing is filtered.

    Shared by the CLI flags and the GUI filter bar (M5-T03): both call this, so the same
    choices give the same search. ``folder`` is a path text; it is normalised by the service.
    """
    if folder is None and not kinds and modified_from is None and modified_to is None:
        return None
    return FilterSpec(
        folder=folder,
        kinds=tuple(kinds),
        modified_from=modified_from,
        modified_to=modified_to,
    )


def _highlight_words(match: PageMatch, query: Query, words: frozenset[str]) -> frozenset[str]:
    """Words to highlight. A fuzzy search also marks, for each query word, the page word that
    shares the most trigrams with it (M3-T10); exact words are always marked."""
    if query.mode is not SearchMode.FUZZY:
        return words
    plain = [term.text for term in query.terms if not term.phrase]
    return words | best_page_words(match.text_search, plain)


def _with_folder_normalized(filters: FilterSpec | None) -> FilterSpec | None:
    """The filters with the folder in the stored form (``--folder`` text is not trusted)."""
    if filters is None or filters.folder is None:
        return filters
    return replace(filters, folder=normalize_folder(filters.folder))
