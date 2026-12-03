"""End-to-end accuracy demo: set A, golden list, a good and a broken searcher (M0-T11).

``run_demo`` generates set A and the golden list into a work folder when they are missing,
runs the baseline searcher and a lossy copy of it, and writes one Markdown and one JSON report
per run. The baseline must pass every verdict; the lossy run must fail the recall verdict.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from docsearch.accuracy.golden import GoldenQuery, dump_golden, load_golden
from docsearch.accuracy.metrics import Completeness, completeness
from docsearch.accuracy.report import write_json, write_markdown
from docsearch.accuracy.runner import (
    SearchFn,
    SearchRun,
    Targets,
    TextRun,
    Verdict,
    evaluate,
    run_search,
    run_text,
)
from docsearch_testkit.baseline import BaselineSearcher, LossySearcher, truth_text_fn
from docsearch_testkit.golden_gen import build_golden
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import TRUTH_SUFFIX, iter_truth

SET_A_NAME = "set_a"
GOLDEN_NAME = "golden.toml"
BASELINE = "baseline"
LOSSY = "lossy"
BROKEN_RUNS = frozenset({LOSSY})
LOSSY_DROP_EVERY = 3


def run_demo(work_dir: Path, out_dir: Path, *, count: int = 60) -> dict[str, list[Verdict]]:
    """Run both searchers on set A and return the verdicts of each run, keyed by run name.

    An existing set A or golden list in ``work_dir`` is reused, not regenerated.
    """
    set_a = _ensure_set_a(work_dir, count)
    queries = _ensure_golden(work_dir, set_a)
    all_files = [truth.file for _, truth in iter_truth(set_a)]
    truth_rows = [
        (truth.file, unit.number, unit.text)
        for _, truth in iter_truth(set_a)
        for unit in truth.units
    ]
    text_run = run_text(truth_rows, truth_text_fn(set_a))
    files = completeness(all_files, indexed=set(all_files), failed=set())
    baseline = BaselineSearcher(set_a)
    searchers: dict[str, SearchFn] = {
        BASELINE: baseline,
        LOSSY: LossySearcher(baseline, drop_every=LOSSY_DROP_EVERY),
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    return {
        name: _run_one(
            name,
            queries=queries,
            searcher=searcher,
            text_run=text_run,
            files=files,
            out_dir=out_dir,
        )
        for name, searcher in searchers.items()
    }


def summary_line(name: str, verdicts: Sequence[Verdict]) -> str:
    """One line for the command output: pass count, or the recall of a deliberately broken run."""
    passed = sum(1 for v in verdicts if v.passed)
    total = len(verdicts)
    if passed == total:
        note = " (broken searcher NOT caught)" if name in BROKEN_RUNS else ""
        return f"{name}: {passed}/{total} verdicts passed{note}"
    if name in BROKEN_RUNS:
        return f"{name}: recall {_recall(verdicts):.2f} - FAILED (expected)"
    failed = ", ".join(v.name for v in verdicts if not v.passed)
    return f"{name}: {passed}/{total} verdicts passed; FAILED: {failed}"


def as_expected(name: str, verdicts: Sequence[Verdict]) -> bool:
    """True for a good run with every verdict passed, and for a broken run with a failure."""
    all_passed = all(v.passed for v in verdicts)
    return all_passed != (name in BROKEN_RUNS)


def _recall(verdicts: Sequence[Verdict]) -> float:
    return next((v.value for v in verdicts if v.name == "Recall"), float("nan"))


def _ensure_set_a(work_dir: Path, count: int) -> Path:
    set_a = work_dir / SET_A_NAME
    if not (set_a.is_dir() and any(set_a.rglob("*" + TRUTH_SUFFIX))):
        generate_set_a(set_a, count=count)
    return set_a


def _ensure_golden(work_dir: Path, set_a: Path) -> list[GoldenQuery]:
    golden = work_dir / GOLDEN_NAME
    if not golden.is_file():
        dump_golden(build_golden(set_a), golden)
    return load_golden(golden)


def _run_one(
    name: str,
    *,
    queries: Sequence[GoldenQuery],
    searcher: SearchFn,
    text_run: TextRun,
    files: Completeness,
    out_dir: Path,
) -> list[Verdict]:
    search_run: SearchRun = run_search(queries, searcher)
    verdicts = evaluate(search_run, text_run, files, Targets())
    title = f"Accuracy harness demo: {name}"
    write_json(
        out_dir / f"accuracy-{name}.json",
        title=title,
        search=search_run,
        text=text_run,
        completeness=files,
        verdicts=verdicts,
    )
    write_markdown(
        out_dir / f"accuracy-{name}.md",
        title=title,
        search=search_run,
        text=text_run,
        completeness=files,
        verdicts=verdicts,
    )
    return verdicts
