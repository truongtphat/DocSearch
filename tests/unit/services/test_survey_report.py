"""Rendering of a survey report (M1-T08): aggregate-only output, Markdown and derived values."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any

from docsearch.services.survey import SurveyReport
from docsearch.services.survey_report import (
    legacy_font_share,
    ocr_hours,
    problem_line,
    render_markdown,
    report_to_dict,
    scanned_page_share,
    summary_rows,
)
from docsearch.services.survey_tally import FileFact

GENERATED = date(2026, 12, 3)


def _report(root: Path, **overrides: Any) -> SurveyReport:
    """A report with known numbers and file paths under ``root``; no disk access."""
    deep = root / "level_1" / "level_2" / "scan.pdf"
    base = SurveyReport(
        roots=(root,),
        files_seen=12,
        files_ok=10,
        files_failed=2,
        files_by_kind={"pdf": 9, "docx": 3},
        total_bytes=1_234_567,
        pdf_pages=1_000,
        pages_text=600,
        pages_scanned=300,
        pages_mixed=100,
        files_with_scanned_pages=4,
        legacy_font_files=3,
        failures={"encrypted": 1, "corrupt": 1},
        reclassified_files=1,
        largest_files=(
            FileFact(root / "big.pdf", 999_000, 40),
            FileFact(root / "small.docx", 1_000, None),
        ),
        most_pages_files=(FileFact(root / "many.pdf", 500_000, 250),),
        deepest_path=deep,
        deepest_depth=3,
        longest_path_len=len(str(deep)),
        offline_roots=(root / "usb_drive",),
        walk_errors=1,
        ocr_seconds_estimate=7200.0,
        elapsed_seconds=12.5,
    )
    return replace(base, **overrides)


def _all_keys(value: object) -> set[str]:
    """Every dict key at any depth, so a nested ``path`` key cannot hide."""
    keys: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            keys.add(str(key))
            keys |= _all_keys(item)
    elif isinstance(value, list):
        for item in value:
            keys |= _all_keys(item)
    return keys


def test_aggregate_only_has_no_paths(tmp_path: Path) -> None:
    report = _report(tmp_path / "private_root")

    data = report_to_dict(report, include_paths=False)
    text = json.dumps(data, ensure_ascii=False)

    assert _all_keys(data).isdisjoint({"path", "roots", "offline_roots", "deepest_path"})
    assert "private_root" not in text
    assert str(tmp_path) not in text
    assert data["offline_root_count"] == 1
    assert data["deepest_depth"] == 3
    assert data["largest_files"] == [
        {"size": 999_000, "pages": 40},
        {"size": 1_000, "pages": None},
    ]


def test_with_paths_keeps_paths_with_slashes(tmp_path: Path) -> None:
    report = _report(tmp_path / "root")

    data = report_to_dict(report, include_paths=True)

    assert data["roots"] == [(tmp_path / "root").as_posix()]
    assert data["largest_files"] == [
        {"path": (tmp_path / "root" / "big.pdf").as_posix(), "size": 999_000, "pages": 40},
        {"path": (tmp_path / "root" / "small.docx").as_posix(), "size": 1_000, "pages": None},
    ]
    assert "\\" not in json.dumps(data)


def test_every_report_field_is_present(tmp_path: Path) -> None:
    data = report_to_dict(_report(tmp_path), include_paths=True)

    expected = {
        "files_seen",
        "files_ok",
        "files_failed",
        "files_by_kind",
        "total_bytes",
        "pdf_pages",
        "pages_text",
        "pages_scanned",
        "pages_mixed",
        "files_with_scanned_pages",
        "legacy_font_files",
        "failures",
        "reclassified_files",
        "largest_files",
        "most_pages_files",
        "deepest_depth",
        "longest_path_len",
        "walk_errors",
        "ocr_seconds_estimate",
        "elapsed_seconds",
    }
    assert expected <= set(data)


def test_derived_values(tmp_path: Path) -> None:
    report = _report(tmp_path)

    data = report_to_dict(report, include_paths=False)

    assert data["scanned_page_share"] == 0.4
    assert data["ocr_hours_estimate"] == 2.0
    assert data["legacy_font_share"] == round(3 / 9, 4)
    assert scanned_page_share(report) == 0.4
    assert ocr_hours(replace(report, ocr_seconds_estimate=5400.0)) == 1.5
    assert legacy_font_share(report) == round(3 / 9, 4)


def test_zero_pages_no_division_error(tmp_path: Path) -> None:
    report = _report(
        tmp_path,
        pdf_pages=0,
        pages_scanned=0,
        pages_mixed=0,
        files_by_kind={"docx": 2},
        legacy_font_files=0,
        ocr_seconds_estimate=0.0,
    )

    data = report_to_dict(report, include_paths=False)

    assert data["scanned_page_share"] == 0.0
    assert data["legacy_font_share"] == 0.0
    assert data["ocr_hours_estimate"] == 0.0


def test_markdown_contains_sections_and_numbers(tmp_path: Path) -> None:
    text = render_markdown(_report(tmp_path), include_paths=False, generated=GENERATED)

    for heading in (
        "## Files",
        "## Pages",
        "## Problems",
        "## OCR estimate",
        "## Largest files",
        "## Most pages",
    ):
        assert heading in text
    assert "Generated: 2026-12-03" in text
    assert "1,234,567" in text
    assert "1,000" in text
    assert "| encrypted | 1 |" in text
    assert "| 999,000 | 40 |" in text
    assert str(tmp_path) not in text


def test_markdown_with_paths_lists_file_names(tmp_path: Path) -> None:
    text = render_markdown(_report(tmp_path), include_paths=True, generated=GENERATED)

    assert (tmp_path / "big.pdf").as_posix() in text
    assert "Offline roots" in text


def test_markdown_escapes_pipe_in_paths(tmp_path: Path) -> None:
    report = _report(tmp_path, largest_files=(FileFact(tmp_path / "a|b.pdf", 5, 1),))

    text = render_markdown(report, include_paths=True, generated=GENERATED)

    assert "a\\|b.pdf" in text


def test_markdown_without_problems_says_so(tmp_path: Path) -> None:
    report = _report(tmp_path, failures={})

    text = render_markdown(report, include_paths=False, generated=GENERATED)

    assert "No problems found." in text


def test_summary_rows_and_problem_line(tmp_path: Path) -> None:
    report = _report(tmp_path)

    rows = dict(summary_rows(report))

    assert rows["Files seen"] == "12"
    assert rows["Total size (bytes)"] == "1,234,567"
    assert rows["OCR estimate (hours)"] == "2.0"
    assert problem_line(report) == "Problems: 2 files (corrupt 1, encrypted 1)"
    assert problem_line(replace(report, files_failed=0, failures={})) == "No problems found."
