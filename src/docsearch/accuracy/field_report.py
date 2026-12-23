"""Reports of the field accuracy run (M15-T03): a Markdown file and a JSON file, same numbers.

``write_field_report(path, evaluation, title=...)`` writes ``path`` (Markdown) and the same name
with a ``.json`` suffix. Sections: document types, totals, sure fields, fields. Each group is a
table of its own and groups are never merged. A rate with a zero denominator prints as a dash and
is ``null`` in JSON. Only counts, rates, field names, group names and source names are written:
never a value, a path or document text. The JSON has sorted keys and no clock.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from docsearch.accuracy.field_eval import FieldEvaluation, FieldRow, SourceCount, TypeRow

PERCENT_DIGITS = 2
EMPTY_RATE = "\u2013"
ALL_SOURCES = "all"


def _rate(value: float | None) -> str:
    return EMPTY_RATE if value is None else f"{value * 100:.{PERCENT_DIGITS}f}%"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _source_text(row: FieldRow | SourceCount | TypeRow) -> str:
    return ALL_SOURCES if row.source is None else row.source.value


def _table(header: list[str], rows: list[list[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(_cell(item) for item in row) + " |" for row in rows]
    return lines


def _groups(evaluation: FieldEvaluation) -> list[str]:
    names = {row.group for row in evaluation.group_totals}
    names |= {row.group for row in evaluation.documents}
    return sorted(names)


def _grouped(
    heading: str,
    groups: list[str],
    header: list[str],
    body: Callable[[str], list[list[str]]],
) -> list[str]:
    """One section with one table per group, in group order."""
    lines = [f"## {heading}", ""]
    for group in groups:
        lines += [f"### Group {_cell(group)}", "", *_table(header, body(group)), ""]
    return lines


def _type_rows(evaluation: FieldEvaluation, group: str) -> list[list[str]]:
    return [
        [
            _source_text(row),
            row.doc_type.value,
            str(row.expected),
            str(row.read),
            str(row.right),
            _rate(row.precision),
            _rate(row.recall),
        ]
        for row in evaluation.types
        if row.group == group
    ]


def _document_counts(evaluation: FieldEvaluation) -> dict[tuple[str, str], int]:
    return {(row.group, _source_text(row)): row.documents for row in evaluation.documents}


def _total_rows(evaluation: FieldEvaluation, group: str) -> list[list[str]]:
    counts = _document_counts(evaluation)
    rows = [row for row in evaluation.totals if row.group == group]
    rows += [row for row in evaluation.group_totals if row.group == group]
    return [
        [
            _source_text(row),
            str(counts.get((group, _source_text(row)), 0)),
            str(row.score.tp),
            str(row.score.fp),
            str(row.score.fn),
            _rate(row.precision),
            _rate(row.recall),
        ]
        for row in rows
    ]


def _sure_rows(evaluation: FieldEvaluation, group: str) -> list[list[str]]:
    return [
        [
            _source_text(row),
            row.score.name,
            str(row.sure_tp),
            str(row.sure_fp),
            _rate(row.sure_precision),
            _rate(row.sure_share),
        ]
        for row in evaluation.fields
        if row.group == group
    ]


def _field_rows(evaluation: FieldEvaluation, group: str) -> list[list[str]]:
    return [
        [
            _source_text(row),
            row.score.name,
            str(row.score.tp),
            str(row.score.fp),
            str(row.score.fn),
            _rate(row.precision),
            _rate(row.recall),
        ]
        for row in evaluation.fields
        if row.group == group
    ]


def _markdown(evaluation: FieldEvaluation, title: str) -> str:
    groups = _groups(evaluation)
    lines = [
        f"# {_cell(title)}",
        "",
        "Counts, rates, field names and group names only. Held-out and tuning results are "
        "separate tables.",
        "",
        *_grouped(
            "Document types",
            groups,
            ["Source", "Type", "Expected", "Read", "Right", "Precision", "Recall"],
            lambda group: _type_rows(evaluation, group),
        ),
        *_grouped(
            "Totals",
            groups,
            ["Source", "Documents", "TP", "FP", "FN", "Precision", "Recall"],
            lambda group: _total_rows(evaluation, group),
        ),
        *_grouped(
            "Sure fields",
            groups,
            ["Source", "Field", "Sure TP", "Sure FP", "Sure precision", "Share sure"],
            lambda group: _sure_rows(evaluation, group),
        ),
        *_grouped(
            "Fields",
            groups,
            ["Source", "Field", "TP", "FP", "FN", "Precision", "Recall"],
            lambda group: _field_rows(evaluation, group),
        ),
    ]
    return "\n".join(lines) + "\n"


def _row_json(row: FieldRow) -> dict[str, Any]:
    return {
        "group": row.group,
        "source": None if row.source is None else row.source.value,
        "name": row.score.name,
        "tp": row.score.tp,
        "fp": row.score.fp,
        "fn": row.score.fn,
        "precision": row.precision,
        "recall": row.recall,
        "sure_tp": row.sure_tp,
        "sure_fp": row.sure_fp,
        "sure_precision": row.sure_precision,
        "sure_share": row.sure_share,
    }


def _type_json(row: TypeRow) -> dict[str, Any]:
    return {
        "group": row.group,
        "source": row.source.value,
        "doc_type": row.doc_type.value,
        "expected": row.expected,
        "read": row.read,
        "right": row.right,
        "precision": row.precision,
        "recall": row.recall,
    }


def _documents_json(row: SourceCount) -> dict[str, Any]:
    return {"group": row.group, "source": row.source.value, "documents": row.documents}


def _json_payload(evaluation: FieldEvaluation, title: str) -> dict[str, Any]:
    return {
        "title": title,
        "document_types": [_type_json(row) for row in evaluation.types],
        "documents": [_documents_json(row) for row in evaluation.documents],
        "totals": [_row_json(row) for row in evaluation.totals],
        "group_totals": [_row_json(row) for row in evaluation.group_totals],
        "fields": [_row_json(row) for row in evaluation.fields],
    }


def write_field_report(path: Path, evaluation: FieldEvaluation, *, title: str) -> None:
    """Write the Markdown report to ``path`` and the JSON report next to it (``.json``)."""
    path.write_text(_markdown(evaluation, title), encoding="utf-8", newline="\n")
    body = json.dumps(
        _json_payload(evaluation, title), ensure_ascii=False, indent=2, sort_keys=True
    )
    path.with_suffix(".json").write_text(body + "\n", encoding="utf-8", newline="\n")
