"""End-to-end accuracy harness check: the baseline passes, a lossy searcher is caught (M0-T11)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from docsearch.accuracy.runner import Verdict
from docsearch_testkit.harness_demo import BASELINE, LOSSY, run_demo

DEMO_COUNT = 15


@pytest.fixture(scope="module")
def demo(tmp_path_factory: pytest.TempPathFactory) -> tuple[dict[str, list[Verdict]], Path]:
    """Run the demo once for the whole module: generated set A, both searchers, reports."""
    work = tmp_path_factory.mktemp("work")
    out = tmp_path_factory.mktemp("reports")
    return run_demo(work, out, count=DEMO_COUNT), out


def _verdict(verdicts: list[Verdict], name: str) -> Verdict:
    matches = [v for v in verdicts if v.name == name]
    assert len(matches) == 1, f"expected exactly one verdict named {name!r}"
    return matches[0]


def test_baseline_scores_perfect(demo: tuple[dict[str, list[Verdict]], Path]) -> None:
    results, _ = demo
    verdicts = results[BASELINE]
    assert verdicts
    assert all(v.passed for v in verdicts), [v.name for v in verdicts if not v.passed]
    assert _verdict(verdicts, "Recall").value == 1.0
    assert _verdict(verdicts, "Page accuracy").value == 1.0
    assert _verdict(verdicts, "Text CER (text)").value == 0.0


def test_lossy_is_detected(demo: tuple[dict[str, list[Verdict]], Path]) -> None:
    results, out = demo
    recall = _verdict(results[LOSSY], "Recall")
    assert not recall.passed
    assert recall.value < 1.0
    report = json.loads((out / f"accuracy-{LOSSY}.json").read_text(encoding="utf-8"))
    assert report["search"]["overall"]["failed_ids"]


def test_reports_written(demo: tuple[dict[str, list[Verdict]], Path]) -> None:
    _, out = demo
    for name in (BASELINE, LOSSY):
        for suffix in (".md", ".json"):
            path = out / f"accuracy-{name}{suffix}"
            assert path.is_file(), path.name
            assert path.stat().st_size > 0, path.name
