"""Field report (M15-T03): exact numbers, separate groups, no values, valid sorted JSON."""

from __future__ import annotations

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

from docsearch.accuracy.field_eval import FieldEvaluation, evaluate
from docsearch.accuracy.field_report import write_field_report
from docsearch.domain.document_fields import DocumentType
from tests.accuracy.field_support import exp, expected, read, record

MARKER = "MARKER-VALUE-7Q2Z"
CONTRACT = DocumentType.CONTRACT


def _evaluation() -> FieldEvaluation:
    tuning = [
        (
            expected(CONTRACT, "tuning", exp("title", MARKER), exp("end_date", date(2026, 1, 1))),
            record(CONTRACT, read("title", MARKER), read("end_date", date(2026, 2, 2))),
        ),
        (expected(None, "tuning"), record(DocumentType.INVOICE, read("total", Decimal("7")))),
    ]
    held_out = [
        (
            expected(CONTRACT, "held_out", exp("title", "Held out A")),
            record(CONTRACT, read("title", "Held out B")),
        ),
    ]
    return evaluate([*tuning, *held_out])


def _group_block(text: str, section: str, group: str) -> str:
    """The table of one group inside one ``## section``, up to the next heading."""
    body = text.split(f"\n## {section}\n", 1)[1].split("\n## ", 1)[0]
    return body.split(f"### Group {group}\n", 1)[1].split("\n### ", 1)[0]


def _write(tmp_path: Path, evaluation: FieldEvaluation) -> tuple[str, str]:
    path = tmp_path / "field.md"
    write_field_report(path, evaluation, title="Fields")
    return path.read_text(encoding="utf-8"), path.with_suffix(".json").read_text(encoding="utf-8")


def test_markdown_holds_the_exact_numbers(tmp_path: Path) -> None:
    markdown, _ = _write(tmp_path, _evaluation())
    tuning = _group_block(markdown, "Fields", "tuning")
    assert "| text | title | 1 | 0 | 0 | 100.00% | 100.00% |" in tuning
    assert "| text | end_date | 0 | 1 | 1 | 0.00% | 0.00% |" in tuning
    assert "| text | total | 0 | 1 | 0 | 0.00% | \u2013 |" in tuning


def test_tuning_and_held_out_are_separate_tables(tmp_path: Path) -> None:
    markdown, _ = _write(tmp_path, _evaluation())
    held_out = _group_block(markdown, "Fields", "held_out")
    assert "| text | title | 0 | 1 | 1 | 0.00% | 0.00% |" in held_out
    assert "end_date" not in held_out
    assert "total" not in held_out


def test_document_types_are_per_group(tmp_path: Path) -> None:
    markdown, _ = _write(tmp_path, _evaluation())
    tuning = _group_block(markdown, "Document types", "tuning")
    assert "| text | contract | 1 | 1 | 1 | 100.00% | 100.00% |" in tuning
    assert "| text | invoice | 0 | 1 | 0 | 0.00% | \u2013 |" in tuning
    held_out = _group_block(markdown, "Document types", "held_out")
    assert "| text | contract | 1 | 1 | 1 | 100.00% | 100.00% |" in held_out


def test_a_marker_used_as_a_value_is_in_neither_file(tmp_path: Path) -> None:
    markdown, text = _write(tmp_path, _evaluation())
    assert MARKER not in markdown
    assert MARKER not in text


def test_json_is_valid_with_sorted_keys(tmp_path: Path) -> None:
    _, text = _write(tmp_path, _evaluation())
    data = json.loads(text)
    assert data["title"] == "Fields"
    assert len(data["fields"]) == 4
    assert text == json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def test_zero_denominator_is_a_dash_in_markdown_and_null_in_json(tmp_path: Path) -> None:
    evaluation = evaluate([(expected(CONTRACT, "tuning", exp("title", "A")), None)])
    markdown, text = _write(tmp_path, evaluation)
    assert "| text | title | 0 | 0 | 1 | \u2013 | 0.00% |" in markdown
    assert json.loads(text)["fields"][0]["precision"] is None
