"""Tests for the accuracy runner with injected fake engines and text stores (M0-T10)."""

from __future__ import annotations

import pytest

from docsearch.accuracy.golden import GoldenQuery, Location, QueryOptions
from docsearch.accuracy.metrics import completeness
from docsearch.accuracy.runner import (
    QueryError,
    Targets,
    evaluate,
    run_search,
    run_text,
)

A1 = Location("a.pdf", 1)
A2 = Location("a.pdf", 2)
B1 = Location("b.pdf", 1)
C3 = Location("c.pdf", 3)
D1 = Location("d.pdf", 1)
E1 = Location("e.pdf", 1)
F1 = Location("f.pdf", 1)

# Six queries with unique texts, so a fake engine can answer by query text.
ANSWERS: dict[str, tuple[Location, ...]] = {
    "alpha": (A1,),
    "beta": (A2, B1),
    "gamma": (C3,),
    "delta": (D1,),
    "epsilon": (E1,),
    "zeta": (F1,),
}


def _queries() -> list[GoldenQuery]:
    return [
        GoldenQuery(
            id=f"q{index}",
            query=text,
            expect=ANSWERS[text],
            must_not=(),
            options=QueryOptions(),
            tags=frozenset({"word"}) if index % 2 else frozenset({"phrase"}),
            author="tester",
        )
        for index, text in enumerate(ANSWERS, start=1)
    ]


def _exact_engine(query: str, options: QueryOptions) -> tuple[Location, ...]:
    return ANSWERS[query]


def test_run_search_with_fake_engine() -> None:
    run = run_search(_queries(), _exact_engine)

    assert run.overall.recall == 1.0
    assert run.overall.page_accuracy == 1.0
    assert run.overall.failed_ids == ()
    assert run.errors == ()
    assert set(run.by_tag) == {"word", "phrase"}
    verdicts = evaluate(run, None, None, Targets())
    assert [v.name for v in verdicts] == ["Recall", "Page accuracy", "Must-not violations"]
    assert all(v.passed for v in verdicts)


def test_run_search_engine_drops_results() -> None:
    calls = {"count": 0}

    def dropping_engine(query: str, options: QueryOptions) -> tuple[Location, ...]:
        calls["count"] += 1
        if calls["count"] % 3 == 0:
            return ()
        return ANSWERS[query]

    run = run_search(_queries(), dropping_engine)

    assert run.overall.recall < 1.0
    assert run.overall.failed_ids == ("q3", "q6")
    assert run.query_texts["q3"] == "gamma"
    recall = next(v for v in evaluate(run, None, None, Targets()) if v.name == "Recall")
    assert recall.passed is False
    assert recall.value == pytest.approx(4 / 6)


def test_engine_exception_is_recorded() -> None:
    def broken_for_beta(query: str, options: QueryOptions) -> tuple[Location, ...]:
        if query == "beta":
            raise ValueError("engine broke")
        return ANSWERS[query]

    run = run_search(_queries(), broken_for_beta)

    assert len(run.scores) == 6
    beta = next(s for s in run.scores if s.query_id == "q2")
    assert beta.recall == 0.0
    assert beta.page_accuracy == 0.0
    assert run.errors == (QueryError(query_id="q2", message="ValueError"),)
    assert run.overall.failed_ids == ("q2",)
    others = [s for s in run.scores if s.query_id != "q2"]
    assert all(s.recall == 1.0 for s in others)
    recall = next(v for v in evaluate(run, None, None, Targets()) if v.name == "Recall")
    assert recall.passed is False


def test_run_text_cer_and_missing() -> None:
    truth = [
        ("a.pdf", 1, "hợp đồng"),
        ("a.pdf", 2, "hợp đồng"),
        ("b.pdf", 1, "abc"),
    ]
    stored = {("a.pdf", 1): "hợp đồng", ("a.pdf", 2): "hop đồng"}

    run = run_text(truth, lambda file, unit: stored.get((file, unit)))

    # "hợp đồng" has 8 characters; one wrong accent is 1 edit: CER 1/8.
    assert run.units[0].cer == 0.0
    assert run.units[1].cer == pytest.approx(1 / 8)
    assert run.units[1].cer_no_accents == 0.0
    assert run.units[2].missing is True
    assert run.units[2].cer == 1.0
    assert run.missing == 1
    assert run.mean_cer == pytest.approx((0.0 + 1 / 8 + 1.0) / 3)
    assert run.mean_cer_no_accents == pytest.approx(1 / 3)
    assert [(u.file, u.unit) for u in run.worst] == [("b.pdf", 1), ("a.pdf", 2), ("a.pdf", 1)]


def test_evaluate_uses_text_kind_targets() -> None:
    truth = [("s.pdf", 1, "abcdefghijklmnopqrst")]
    run = run_text(truth, lambda file, unit: "abcdefghijklmnopqrsX")  # 1 error in 20: CER 0.05

    good = evaluate(None, run, None, Targets(), text_kind="ocr_good")
    poor = evaluate(None, run, None, Targets(), text_kind="ocr_poor")

    assert good[0].passed is False
    assert poor[0].passed is True


def test_evaluate_recall_floor_and_completeness() -> None:
    calls = {"count": 0}

    def dropping_engine(query: str, options: QueryOptions) -> tuple[Location, ...]:
        calls["count"] += 1
        return () if calls["count"] % 3 == 0 else ANSWERS[query]

    run = run_search(_queries(), dropping_engine)
    files = completeness(["a.pdf", "b.pdf"], {"a.pdf"}, set())

    default = evaluate(run, None, files, Targets(), text_kind="ocr_good")
    relaxed = evaluate(run, None, None, Targets(), text_kind="ocr_good", recall_min=0.5)

    recall_default = next(v for v in default if v.name == "Recall")
    recall_relaxed = next(v for v in relaxed if v.name == "Recall")
    assert recall_default.passed is False
    assert recall_relaxed.passed is True
    silent = next(v for v in default if v.name == "Silent skips")
    assert silent.value == 1.0
    assert silent.passed is False
