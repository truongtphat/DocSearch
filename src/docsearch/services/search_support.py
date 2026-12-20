"""Helpers of the search service: build the filters and the hits, normalise the folder (M11-T04).

Moved out of ``services/search.py`` so that the service stays small. Pure functions: nothing
here opens the index or reads the clock. ``today`` is a parameter of :func:`with_period`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import date

from docsearch.domain.enums import FileKind, FileState, TextSource
from docsearch.domain.models import FileGroup, PageMatch, SearchHit
from docsearch.domain.search_explain import SearchExplanation
from docsearch.domain.search_spec import BrowsedFile, FilterSpec, Period
from docsearch.search.explain import explain_query, typo_words, word_pieces
from docsearch.search.file_groups import FileMatches
from docsearch.search.fuzzy import best_page_words
from docsearch.search.periods import period_bounds
from docsearch.search.query import MatchType, Query, SearchMode, normalize_folder
from docsearch.services.preview_words import classify_word
from docsearch.text.finance import FinanceTokenizer
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch.text.query_pieces import typed_words
from docsearch.text.snippet import build_snippet, words_containing, words_with_prefix

# Label shown for one unit of each file kind (extractors declare the same labels).
UNIT_LABELS: dict[FileKind, str] = {
    FileKind.PDF: "page",
    FileKind.DOCX: "section",
    FileKind.DOC: "section",
    FileKind.XLSX: "sheet",
    FileKind.EINVOICE: "page",
    FileKind.OTHER_XML: "page",
}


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


def with_period(
    filters: FilterSpec | None, period: Period | None, today: date
) -> FilterSpec | None:
    """``filters`` with From/To set to the period's days (the period replaces any dates).

    ``None`` period leaves ``filters`` unchanged.
    """
    if period is None:
        return filters
    first, last = period_bounds(period, today)
    base = FilterSpec() if filters is None else filters
    return replace(base, modified_from=first, modified_to=last)


def highlight_words(match: PageMatch, query: Query, words: frozenset[str]) -> frozenset[str]:
    """Words to highlight. A fuzzy search also marks, for each query word, the page word that
    shares the most trigrams with it (M3-T10); exact words are always marked.

    A prefix search marks the page words that start with a typed word; a contains search marks
    the page words that contain a single-word term (M11-T01). A contains term with a space is
    marked only where its words match whole, through ``words``/``sequences`` (see
    :func:`words_containing`)."""
    if query.mode is SearchMode.FUZZY:
        plain = [term.text for term in query.terms if not term.phrase]
        return words | best_page_words(match.text_search, plain)
    if query.match is MatchType.PREFIX:
        prefixes = [term.text for term in query.terms if term.prefix]
        return words | words_with_prefix(match.text_search, prefixes)
    if query.match is MatchType.CONTAINS:
        return words | words_containing(match.text_search, [term.text for term in query.terms])
    return words


def with_folder_normalized(filters: FilterSpec | None) -> FilterSpec | None:
    """The filters with the folder in the stored form (``--folder`` text is not trusted)."""
    if filters is None or filters.folder is None:
        return filters
    return replace(filters, folder=normalize_folder(filters.folder))


def search_form(match: PageMatch, query: Query, normalizer: Normalizer) -> str:
    """The page's text in the same form as the query terms: accents kept for exact search."""
    if query.mode is not SearchMode.EXACT:
        return match.text_search
    return normalizer.normalize_for_search(to_nfc(match.text_original), keep_accents=True)


def explanation_of(
    text: str, query: Query, finance: FinanceTokenizer, normalizer: Normalizer
) -> SearchExplanation:
    """What ``text`` looked for, from its parsed ``query`` (M14-T07). Opens no index."""
    return explain_query(query, word_pieces(text), finance, normalizer, typo_words)


def typed_of(text: str) -> frozenset[str]:
    """The words typed in ``text`` (filters left out), as ``classify_word`` compares them."""
    return typed_words(piece.text for piece in word_pieces(text))


def build_hit(
    match: PageMatch,
    query: Query,
    words: frozenset[str],
    sequences: frozenset[tuple[str, ...]],
    normalizer: Normalizer,
    *,
    typed: frozenset[str],
) -> SearchHit:
    """One hit of a page: its snippet with the matched words highlighted (M2-T10).

    ``typed`` are the words the user typed (see :func:`typed_of`); each highlight gets its kind.
    """
    hit_words = highlight_words(match, query, words)
    snippet = build_snippet(
        match.text_original,
        search_form(match, query, normalizer),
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
        file_mtime_ns=match.file_mtime_ns,
        file_id=match.file_id,
        highlight_kinds=tuple(
            classify_word(snippet.text[start:end], typed) for start, end in snippet.highlights
        ),
    )


def browsed_hit(file: BrowsedFile) -> SearchHit:
    """A browsed file as a hit on unit 1 with no snippet (M11-T13).

    The flat list, preview, open and print work on it unchanged. The empty snippet marks a
    browse row in the list.
    """
    return SearchHit(
        file_path=file.path,
        kind=file.kind,
        unit_label=UNIT_LABELS[file.kind],
        unit_number=1,
        snippet="",
        highlights=(),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=0.0,
        needs_ocr=file.state is FileState.OCR_PENDING,
        file_mtime_ns=file.mtime_ns,
        file_id=file.file_id,
    )


def build_file_group(
    group: FileMatches,
    query: Query,
    words: frozenset[str],
    sequences: frozenset[tuple[str, ...]],
    normalizer: Normalizer,
    *,
    typed: frozenset[str],
) -> FileGroup:
    """Build the hits of a file. ``group.matches`` is best first; the hits are shown by unit."""
    ranked = tuple(
        build_hit(match, query, words, sequences, normalizer, typed=typed)
        for match in group.matches
    )
    best = ranked[0]
    hits = tuple(sorted(ranked, key=lambda hit: hit.unit_number))
    return FileGroup(
        file_path=best.file_path,
        kind=best.kind,
        needs_ocr=best.needs_ocr,
        hit_count=group.hit_count,
        units=group.units,
        best=best,
        hits=hits,
        score=best.score,
    )
