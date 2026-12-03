"""Tests for the accuracy report files: presence, layout, content and privacy (M0-T10)."""

from __future__ import annotations

import json
from pathlib import Path

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.accuracy.metrics import Completeness, completeness
from docsearch.accuracy.report import write_json, write_markdown
from docsearch.accuracy.runner import SearchRun, Targets, TextRun, evaluate, run_search, run_text

CANARY = "zqxcanary7741"

LOCATIONS = {
    "alpha": (Location("a.pdf", 1),),
    "beta": (Location("b.pdf", 2),),
    "gamma": (Location("c.pdf"),),
    "delta": (Location("d.pdf", 1),),
}


def _queries() -> list[GoldenQuery]:
    return [
        GoldenQuery(
            id=f"q{index}",
            query=text,
            expect=LOCATIONS[text],
            must_not=(),
            options=QueryOptions(),
            tags=frozenset({"word"}),
            author="tester",
        )
        for index, text in enumerate(LOCATIONS, start=1)
    ]


def _engine(query: str, options: QueryOptions) -> tuple[Location, ...]:
    # Drops the answer for "beta" so the report has a failed query and a missed location.
    return () if query == "beta" else LOCATIONS[query]


def _build(
    truth_text: str,
) -> tuple[SearchRun, TextRun, Completeness]:
    search = run_search(_queries(), _engine)
    text = run_text(
        [("a.pdf", 1, truth_text), ("e.pdf", 1, "bản ghi")],
        lambda file, unit: None if file == "e.pdf" else "stored text",
    )
    files = completeness(["a.pdf", "e.pdf"], {"a.pdf"}, set())
    return search, text, files


def _write_both(tmp_path: Path, truth_text: str) -> tuple[Path, Path, str, str]:
    search, text, files = _build(truth_text)
    verdicts = evaluate(search, text, files, Targets(), text_kind="text")
    md_path = tmp_path / "report.md"
    json_path = tmp_path / "report.json"
    write_markdown(
        md_path,
        title="Accuracy run",
        search=search,
        text=text,
        completeness=files,
        verdicts=verdicts,
    )
    write_json(
        json_path,
        title="Accuracy run",
        search=search,
        text=text,
        completeness=files,
        verdicts=verdicts,
    )
    return (
        md_path,
        json_path,
        md_path.read_text(encoding="utf-8"),
        json_path.read_text(encoding="utf-8"),
    )


def test_report_files_written(tmp_path: Path) -> None:
    md_path, json_path, markdown, raw_json = _write_both(tmp_path, "truth text")

    assert md_path.is_file()
    assert json_path.is_file()
    assert "| Measure | Value | Target | Result |" in markdown
    recall_row = next(line for line in markdown.splitlines() if line.startswith("| Recall |"))
    assert "❌" in recall_row
    assert "✅" in markdown
    assert "| beta |" in markdown
    data = json.loads(raw_json)
    assert {"verdicts", "search", "text", "completeness"} <= set(data)
    assert data["search"]["overall"]["failed_ids"] == ["q2"]
    assert data["completeness"]["silent_skips"] == ["e.pdf"]


def test_report_contains_no_page_text(tmp_path: Path) -> None:
    truth = f"Hợp đồng số 12 {CANARY} đã ký"
    _md_path, _json_path, markdown, raw_json = _write_both(tmp_path, truth)

    assert CANARY not in markdown
    assert CANARY not in raw_json
    assert "Hợp đồng" not in markdown
