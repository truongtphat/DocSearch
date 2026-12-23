"""Result types of the field accuracy run (M15-T03): rows of counts and rates.

Rates are ``None`` when the denominator is zero: nothing read is never shown as 100%. The rows
are built by ``field_eval_tally``; ``field_eval`` re-exports them.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.accuracy.einvoice_fields import FieldScore
from docsearch.domain.document_fields import DocumentType, RecordSource

ALL_FIELDS: str = "(all fields)"


def _rate(part: int, whole: int) -> float | None:
    return None if whole == 0 else part / whole


@dataclass(frozen=True, slots=True)
class FieldRow:
    """Counts of one field name (or all fields) in one group and source.

    Attributes:
        group: Set name. Groups are never merged.
        source: Where the text came from; None for a group total.
        score: TP, FP and FN; ``name`` is the field name or ``ALL_FIELDS``.
        sure_tp: TP among fields read at level ``sure``.
        sure_fp: FP among fields read at level ``sure``.
    """

    group: str
    source: RecordSource | None
    score: FieldScore
    sure_tp: int = 0
    sure_fp: int = 0

    @property
    def precision(self) -> float | None:
        return _rate(self.score.tp, self.score.tp + self.score.fp)

    @property
    def recall(self) -> float | None:
        return _rate(self.score.tp, self.score.tp + self.score.fn)

    @property
    def sure_precision(self) -> float | None:
        return _rate(self.sure_tp, self.sure_tp + self.sure_fp)

    @property
    def sure_share(self) -> float | None:
        """Share of the read fields that were read at level ``sure``."""
        return _rate(self.sure_tp + self.sure_fp, self.score.tp + self.score.fp)


@dataclass(frozen=True, slots=True)
class TypeRow:
    """Document type counts in one group and source.

    Attributes:
        group: Set name.
        source: Where the text came from.
        doc_type: Contract or invoice.
        expected: Documents that really are this type.
        read: Documents read as this type.
        right: Documents that are this type and were read as it.
    """

    group: str
    source: RecordSource
    doc_type: DocumentType
    expected: int
    read: int
    right: int

    @property
    def precision(self) -> float | None:
        return _rate(self.right, self.read)

    @property
    def recall(self) -> float | None:
        return _rate(self.right, self.expected)


@dataclass(frozen=True, slots=True)
class SourceCount:
    """Number of documents in one group and source."""

    group: str
    source: RecordSource
    documents: int


@dataclass(frozen=True, slots=True)
class FieldEvaluation:
    """The result of ``evaluate``; every tuple is sorted.

    Attributes:
        fields: One row per (group, source, field name).
        totals: One row per (group, source) over all fields.
        group_totals: One row per group over all sources.
        types: One row per (group, source, document type).
        documents: One row per (group, source).
    """

    fields: tuple[FieldRow, ...] = ()
    totals: tuple[FieldRow, ...] = ()
    group_totals: tuple[FieldRow, ...] = ()
    types: tuple[TypeRow, ...] = ()
    documents: tuple[SourceCount, ...] = ()
