"""Reports of the e-invoice accuracy run (M13-T13): a Markdown file and a JSON file, same numbers.

Only counts, rates, rule codes, outcome and reason codes are written: no path, no field value,
no document text. The JSON has sorted keys and no clock, so two runs on the same results give
the same bytes. ``write_einvoice_report(path, ...)`` writes ``path`` (Markdown) and the same
name with a ``.json`` suffix.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from docsearch.accuracy.einvoice_eval import FieldReport
from docsearch.accuracy.einvoice_flags import FlagReport

PERCENT_DIGITS = 2


def _rate(value: float) -> str:
    return f"{value * 100:.{PERCENT_DIGITS}f}%"


def _cell(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def _json_payload(fields: FieldReport, flags: FlagReport) -> dict[str, Any]:
    return {
        "fields": [
            {
                "name": item.name,
                "tp": item.tp,
                "fp": item.fp,
                "fn": item.fn,
                "precision": item.precision,
                "recall": item.recall,
            }
            for item in fields.fields
        ],
        "files": [
            {
                "group": row.group,
                "expected": row.expected,
                "outcome": row.outcome,
                "reason": row.reason,
                "count": row.count,
            }
            for row in fields.files
        ],
        "files_total": fields.total,
        "outcome_mismatches": fields.mismatches,
        "flags": [
            {
                "code": row.code,
                "expected": row.expected,
                "raised": row.raised,
                "missed": row.missed,
                "false_alarms": row.false_alarms,
            }
            for row in flags.rows
        ],
        "invoices_checked": flags.checked,
        "invoices_exact": flags.exact,
    }


def _field_section(fields: FieldReport) -> list[str]:
    lines = [
        "## Fields",
        "",
        "| Field | TP | FP | FN | Precision | Recall |",
        "|---|---|---|---|---|---|",
    ]
    for item in fields.fields:
        lines.append(
            f"| {_cell(item.name)} | {item.tp} | {item.fp} | {item.fn} | "
            f"{_rate(item.precision)} | {_rate(item.recall)} |"
        )
    return lines


def _files_section(fields: FieldReport) -> list[str]:
    lines = [
        "## Files",
        "",
        f"Files: {fields.total}; outcome differs from expected: {fields.mismatches}.",
        "",
        "| Group | Expected | Outcome | Reason | Files |",
        "|---|---|---|---|---|",
    ]
    for row in fields.files:
        lines.append(
            f"| {_cell(row.group)} | {_cell(row.expected)} | {_cell(row.outcome)} | "
            f"{_cell(row.reason)} | {row.count} |"
        )
    return lines


def _flags_section(flags: FlagReport) -> list[str]:
    lines = [
        "## Flags",
        "",
        f"Invoices checked: {flags.checked}; exact: {flags.exact}.",
        "",
        "| Rule | Expected | Raised | Missed | False alarms |",
        "|---|---|---|---|---|",
    ]
    for row in flags.rows:
        lines.append(
            f"| {_cell(row.code)} | {row.expected} | {row.raised} | {row.missed} | "
            f"{row.false_alarms} |"
        )
    return lines


def write_einvoice_report(path: Path, fields: FieldReport, flags: FlagReport) -> None:
    """Write the Markdown report to ``path`` and the JSON report next to it (``.json``)."""
    lines = ["# E-invoice accuracy (synthetic set)", ""]
    lines += [*_field_section(fields), "", *_files_section(fields), "", *_flags_section(flags)]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    body = json.dumps(_json_payload(fields, flags), ensure_ascii=False, indent=2, sort_keys=True)
    path.with_suffix(".json").write_text(body + "\n", encoding="utf-8", newline="\n")
