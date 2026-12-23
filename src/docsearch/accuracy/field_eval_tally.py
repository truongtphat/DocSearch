"""Streaming counts of the field accuracy run (M15-T03): the state ``evaluate`` fills.

Keeps counts only, keyed by group, source and field name (or document type). Totals are summed
when the result is built. Nothing here holds a value or a document.
"""

from __future__ import annotations

from dataclasses import dataclass

from docsearch.accuracy.einvoice_fields import FieldScore
from docsearch.accuracy.field_eval_result import (
    ALL_FIELDS,
    FieldEvaluation,
    FieldRow,
    SourceCount,
    TypeRow,
)
from docsearch.domain.document_fields import DocumentType, RecordSource


@dataclass(slots=True)
class _Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0
    sure_tp: int = 0
    sure_fp: int = 0

    def merge(self, other: _Counts) -> None:
        self.tp += other.tp
        self.fp += other.fp
        self.fn += other.fn
        self.sure_tp += other.sure_tp
        self.sure_fp += other.sure_fp


@dataclass(slots=True)
class _TypeCount:
    expected: int = 0
    read: int = 0
    right: int = 0


class Tally:
    """Streaming counts, keyed by group, source and field name or document type."""

    def __init__(self) -> None:
        self.fields: dict[tuple[str, RecordSource, str], _Counts] = {}
        self.types: dict[tuple[str, RecordSource, DocumentType], _TypeCount] = {}
        self.documents: dict[tuple[str, RecordSource], int] = {}

    def add(
        self,
        group: str,
        source: RecordSource,
        name: str,
        *,
        tp: int = 0,
        fp: int = 0,
        fn: int = 0,
        sure: bool = False,
    ) -> None:
        slot = self.fields.setdefault((group, source, name), _Counts())
        slot.tp += tp
        slot.fp += fp
        slot.fn += fn
        if sure:
            slot.sure_tp += tp
            slot.sure_fp += fp

    def document(
        self,
        group: str,
        source: RecordSource,
        expected_type: DocumentType | None,
        record_type: DocumentType | None,
    ) -> None:
        """Count one document: its expected type, its read type, and whether they agree."""
        key = (group, source)
        self.documents[key] = self.documents.get(key, 0) + 1
        if expected_type is not None:
            self._type(group, source, expected_type).expected += 1
        if record_type is not None:
            self._type(group, source, record_type).read += 1
            if record_type is expected_type:
                self._type(group, source, record_type).right += 1

    def _type(self, group: str, source: RecordSource, doc_type: DocumentType) -> _TypeCount:
        return self.types.setdefault((group, source, doc_type), _TypeCount())

    def result(self) -> FieldEvaluation:
        field_rows = tuple(
            FieldRow(group, source, FieldScore(name, c.tp, c.fp, c.fn), c.sure_tp, c.sure_fp)
            for (group, source, name), c in sorted(
                self.fields.items(), key=lambda item: (item[0][0], item[0][1].value, item[0][2])
            )
        )
        return FieldEvaluation(
            fields=field_rows,
            totals=_totals(field_rows, by_group=False),
            group_totals=_totals(field_rows, by_group=True),
            types=tuple(
                TypeRow(group, source, doc_type, c.expected, c.read, c.right)
                for (group, source, doc_type), c in sorted(
                    self.types.items(),
                    key=lambda item: (item[0][0], item[0][1].value, item[0][2].value),
                )
            ),
            documents=tuple(
                SourceCount(group, source, count)
                for (group, source), count in sorted(
                    self.documents.items(), key=lambda item: (item[0][0], item[0][1].value)
                )
            ),
        )


def _totals(rows: tuple[FieldRow, ...], *, by_group: bool) -> tuple[FieldRow, ...]:
    """Sum the field rows per (group, source), or per group when ``by_group`` is set."""
    sums: dict[tuple[str, str], tuple[RecordSource | None, _Counts]] = {}
    for row in rows:
        source = None if by_group else row.source
        key = (row.group, "" if source is None else source.value)
        total = sums.setdefault(key, (source, _Counts()))[1]
        total.merge(_Counts(row.score.tp, row.score.fp, row.score.fn, row.sure_tp, row.sure_fp))
    return tuple(
        FieldRow(
            group,
            source,
            FieldScore(ALL_FIELDS, counts.tp, counts.fp, counts.fn),
            counts.sure_tp,
            counts.sure_fp,
        )
        for (group, _), (source, counts) in sorted(sums.items())
    )
