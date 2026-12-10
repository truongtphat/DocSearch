"""Accuracy reports: a JSON file and a Markdown file for one run (M0-T10).

Reports hold numbers, file paths and golden query strings. They never hold page text: the
text runs keep no text, and this module reads none. Output is deterministic (sorted keys, no
clock in the JSON file) so two runs on the same results give the same JSON.
"""

from __future__ import annotations

import dataclasses
import datetime
import json
from collections.abc import Mapping
from enum import Enum
from pathlib import Path
from typing import Any

from docsearch.accuracy.golden import Location
from docsearch.accuracy.metrics import Aggregate, Completeness, QueryScore
from docsearch.accuracy.runner import SearchRun, TextRun, Verdict

MAX_FAILED_ROWS = 50
PASS_MARK = "✅"
FAIL_MARK = "❌"


def write_json(
    path: Path,
    *,
    title: str,
    search: SearchRun | None,
    text: TextRun | None,
    completeness: Completeness | None,
    verdicts: list[Verdict],
) -> None:
    """Write the run as JSON with sorted keys. Dataclasses become dicts, Paths become strings."""
    payload = {
        "title": title,
        "verdicts": verdicts,
        "search": search,
        "text": text,
        "completeness": completeness,
    }
    body = json.dumps(_plain(payload), ensure_ascii=False, indent=2, sort_keys=True)
    path.write_text(body + "\n", encoding="utf-8", newline="\n")


def write_markdown(
    path: Path,
    *,
    title: str,
    search: SearchRun | None,
    text: TextRun | None,
    completeness: Completeness | None,
    verdicts: list[Verdict],
) -> None:
    """Write a readable Markdown report: verdicts first, then each measure that was run."""
    lines = [f"# {_cell(title)}", "", f"Date: {datetime.date.today().isoformat()}", ""]
    lines += _verdict_section(verdicts)
    if search is not None:
        lines += _search_section(search)
    if text is not None:
        lines += _text_section(text)
    if completeness is not None:
        lines += _completeness_section(completeness)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def _plain(value: Any) -> Any:
    """Turn dataclasses, tuples, Paths and enums into JSON-ready values."""
    if dataclasses.is_dataclass(value) and not isinstance(value, type):
        return {f.name: _plain(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_plain(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Enum):
        return value.value
    return value


def _cell(text: str) -> str:
    """Make a value safe for one Markdown table cell: one line, pipes escaped."""
    return " ".join(text.split()).replace("|", "\\|")


def _verdict_section(verdicts: list[Verdict]) -> list[str]:
    rows = [_verdict_row(v) for v in verdicts]
    return [
        "## Verdicts",
        "",
        "| Measure | Value | Target | Result |",
        "| --- | --- | --- | --- |",
        *rows,
        "",
    ]


def _verdict_row(verdict: Verdict) -> str:
    mark = PASS_MARK if verdict.passed else FAIL_MARK
    return f"| {_cell(verdict.name)} | {verdict.value:g} | {_cell(verdict.target)} | {mark} |"


_AGGREGATE_HEADER = [
    "| Scope | Queries | Recall | Precision | Page accuracy | Must-not hits |",
    "| --- | --- | --- | --- | --- | --- |",
]


def _search_section(run: SearchRun) -> list[str]:
    lines = [
        "## Search",
        "",
        f"Queries: {run.overall.count}, seconds: {run.seconds:.2f}",
        "",
        *_AGGREGATE_HEADER,
        _aggregate_row("overall", run.overall),
        "",
        "### By tag",
        "",
        *_AGGREGATE_HEADER,
        *[_aggregate_row(tag, agg) for tag, agg in run.by_tag.items()],
        "",
        "### By match type",
        "",
        *_AGGREGATE_HEADER,
        *[_aggregate_row(match, agg) for match, agg in run.by_match.items()],
        "",
        *_failed_section(run),
        "",
    ]
    return lines


def _aggregate_row(label: str, agg: Aggregate) -> str:
    return (
        f"| {_cell(label)} | {agg.count} | {agg.recall:.4f} | {agg.precision:.4f} "
        f"| {agg.page_accuracy:.4f} | {agg.must_not_violations} |"
    )


def _failed_section(run: SearchRun) -> list[str]:
    failed = set(run.overall.failed_ids)
    errors = {error.query_id: error.message for error in run.errors}
    rows = [
        _failed_row(score, run.query_texts.get(score.query_id, ""), errors.get(score.query_id))
        for score in run.scores
        if score.query_id in failed
    ]
    lines = [
        "### Failed queries",
        "",
        f"Failed: {len(rows)}",
        "",
        "| Id | Query | Missed locations | Must-not hits | Error |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines += rows[:MAX_FAILED_ROWS]
    if len(rows) > MAX_FAILED_ROWS:
        lines.append(f"\n... {len(rows) - MAX_FAILED_ROWS} more failed queries not shown")
    return lines


def _failed_row(score: QueryScore, query: str, error: str | None) -> str:
    missed = "; ".join(_location(loc) for loc in score.missed) or "none"
    return (
        f"| {_cell(score.query_id)} | {_cell(query)} | {_cell(missed)} "
        f"| {score.must_not_violations} | {_cell(error or '')} |"
    )


def _location(location: Location) -> str:
    if location.page is None:
        return f"{location.file} (any page)"
    return f"{location.file} page {location.page}"


def _text_section(run: TextRun) -> list[str]:
    lines = [
        "## Text",
        "",
        f"Units: {len(run.units)}",
        f"Mean CER: {run.mean_cer:.4f}",
        f"Mean CER without accents: {run.mean_cer_no_accents:.4f}",
        f"Missing: {run.missing}",
        "",
        "### Worst units",
        "",
        "| File | Unit | CER | CER without accents | Missing |",
        "| --- | --- | --- | --- | --- |",
    ]
    for unit in run.worst:
        missing = "yes" if unit.missing else "no"
        lines.append(
            f"| {_cell(unit.file)} | {unit.unit} | {unit.cer:.4f} "
            f"| {unit.cer_no_accents:.4f} | {missing} |"
        )
    return [*lines, ""]


def _completeness_section(completeness: Completeness) -> list[str]:
    lines = [
        "## Completeness",
        "",
        f"Files: {completeness.total}",
        f"Indexed: {completeness.indexed}",
        f"Recorded as failed: {completeness.failed}",
        f"Share indexed or recorded: {completeness.ratio:.2%}",
        f"Silent skips: {len(completeness.silent_skips)}",
    ]
    if completeness.silent_skips:
        lines += ["", "### Silent skips", ""]
        lines += [f"- {_cell(path)}" for path in completeness.silent_skips]
    return [*lines, ""]
