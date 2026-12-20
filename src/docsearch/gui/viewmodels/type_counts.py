"""Per-type counts of the search chips (M14-T08). No Qt: the header draws them.

The chips are All, PDF, Word and Excel. A count is the number of files with a match of the
current search, ignoring the type selection and keeping everything else (text, mode, options,
folder, dates). Each bucket is one ``search_files`` call with one row per page, run off the UI
thread by the view model. Counts are never logged: they come from a query of the user.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileKind
from docsearch.gui.viewmodels.search_contract import SearchBackend, SearchRequest
from docsearch.search.query import FilterSpec
from docsearch.services.search import build_filters

_LOG = logging.getLogger(__name__)
WORD_KINDS: frozenset[FileKind] = frozenset({FileKind.DOCX, FileKind.DOC})


class TypeBucket(StrEnum):
    """One chip of the type row; its value is the chip's key."""

    ALL = "all"
    PDF = "pdf"
    WORD = "word"
    EXCEL = "excel"


BUCKET_KINDS: dict[TypeBucket, frozenset[FileKind]] = {
    TypeBucket.ALL: frozenset(),
    TypeBucket.PDF: frozenset({FileKind.PDF}),
    TypeBucket.WORD: WORD_KINDS,
    TypeBucket.EXCEL: frozenset({FileKind.XLSX}),
}


@dataclass(frozen=True, slots=True)
class TypeCounts:
    """Files with a match, per bucket: ``total`` for All, then one field per type chip."""

    total: int
    pdf: int
    word: int
    excel: int

    def of(self, bucket: TypeBucket) -> int:
        """The count of one chip."""
        by_bucket = {
            TypeBucket.ALL: self.total,
            TypeBucket.PDF: self.pdf,
            TypeBucket.WORD: self.word,
            TypeBucket.EXCEL: self.excel,
        }
        return by_bucket[bucket]


def kinds_of(buckets: Iterable[TypeBucket]) -> frozenset[FileKind]:
    """The file kinds the chips name; All names none (every kind)."""
    kinds: set[FileKind] = set()
    for bucket in buckets:
        kinds |= BUCKET_KINDS[bucket]
    return frozenset(kinds)


def buckets_of(kinds: frozenset[FileKind]) -> frozenset[TypeBucket]:
    """The chips that show a selection of kinds; no kind at all is All."""
    chosen = {
        bucket
        for bucket, bucket_kinds in BUCKET_KINDS.items()
        if bucket_kinds and bucket_kinds & kinds
    }
    return frozenset(chosen) if chosen else frozenset({TypeBucket.ALL})


def panel_kinds(current: frozenset[FileKind], *, pdf: bool, word: bool) -> frozenset[FileKind]:
    """The kinds after the Advanced panel's PDF and Word boxes change. Other kinds are kept."""
    kept = current - BUCKET_KINDS[TypeBucket.PDF] - WORD_KINDS
    if pdf:
        kept |= BUCKET_KINDS[TypeBucket.PDF]
    if word:
        kept |= WORD_KINDS
    return frozenset(kept)


def bucket_filters(filters: FilterSpec | None, kinds: Sequence[str]) -> FilterSpec | None:
    """``filters`` with its kinds replaced by ``kinds``; ``None`` when nothing is left to filter."""
    if filters is None:
        return build_filters(kinds=kinds)
    return replace(filters, kinds=tuple(kinds))


def count_types(service: SearchBackend, request: SearchRequest) -> TypeCounts | None:
    """The four counts of ``request``, or ``None`` when a count query fails (logged by class)."""
    try:
        totals = {bucket: _bucket_total(service, request, bucket) for bucket in TypeBucket}
    except DocSearchError as exc:
        _LOG.warning("type counts not shown: %s", type(exc).__name__)
        return None
    return TypeCounts(
        total=totals[TypeBucket.ALL],
        pdf=totals[TypeBucket.PDF],
        word=totals[TypeBucket.WORD],
        excel=totals[TypeBucket.EXCEL],
    )


def _bucket_total(service: SearchBackend, request: SearchRequest, bucket: TypeBucket) -> int:
    kinds = tuple(sorted(kind.value for kind in BUCKET_KINDS[bucket]))
    result = service.search_files(
        request.text,
        mode=request.mode,
        filters=bucket_filters(request.filters, kinds),
        page=1,
        page_size=1,
        match=request.options.match,
        sort=request.options.sort,
        period=request.options.period,
    )
    return result.total_files
