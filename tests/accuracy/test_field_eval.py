"""Field evaluation (M15-T03): value rules, counting rules with exact counts, sure scores.

Hand-made pairs give exact numbers. The end-to-end test scores the synthetic contracts: records
built from the truth score 1.0 everywhere, and three known damages give exactly the known counts.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from docsearch.accuracy.field_eval import (
    DocumentPair,
    FieldEvaluation,
    FieldRow,
    evaluate,
    same_value,
)
from docsearch.domain.document_fields import (
    DocumentType,
    FieldLevel,
    FieldValue,
    RecordSource,
)
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.field_truth import FIELD_KINDS, FieldTruth, iter_fields
from tests.accuracy.field_support import (
    corrected,
    different,
    exp,
    expected,
    read,
    record,
    to_expected,
    to_record,
)

TUNING = "tuning"
HELD_OUT = "held_out"
CONTRACT = DocumentType.CONTRACT
INVOICE = DocumentType.INVOICE
TEXT = RecordSource.TEXT


def _row(evaluation: FieldEvaluation, name: str, group: str = TUNING) -> FieldRow:
    matches = [
        row
        for row in evaluation.fields
        if row.group == group and row.source is TEXT and row.score.name == name
    ]
    assert len(matches) == 1
    return matches[0]


def _counts(row: FieldRow) -> tuple[int, int, int]:
    return (row.score.tp, row.score.fp, row.score.fn)


def _group_total(evaluation: FieldEvaluation, group: str = TUNING) -> FieldRow:
    matches = [row for row in evaluation.group_totals if row.group == group]
    assert len(matches) == 1
    return matches[0]


@pytest.mark.parametrize(
    ("name", "expected_value", "read_value", "equal"),
    [
        ("title", "Hợp đồng", "Hợp đồng", True),
        ("party_name", "Công ty Hà Nội", "Cong ty Ha Noi", False),
        ("party_name", "Công ty  Hà   Nội", "công ty hà nội", True),
        ("party_name", "Alpha Trading", "Alpho Trading", False),
        ("party_tax_code", "0100000001", "010 000 0001", True),
        ("party_tax_code", "0100-000-001", "0100000001", True),
        ("party_tax_code", "0100000001", "0100000002", False),
        ("total", Decimal("1250.00"), Decimal("1250"), True),
        ("total", Decimal("1250"), Decimal("1251"), False),
        ("signing_date", date(2026, 3, 1), date(2026, 3, 1), True),
        ("signing_date", date(2026, 3, 1), date(2026, 3, 2), False),
        ("total", "1250", Decimal("1250"), False),
        ("title", Decimal("1"), date(2026, 1, 1), False),
        ("payment_terms", "a" * 100, "b" * 5 + "a" * 95, True),
        ("payment_terms", "a" * 100, "b" * 6 + "a" * 94, False),
    ],
)
def test_same_value_rules(
    name: str, expected_value: FieldValue, read_value: FieldValue, equal: bool
) -> None:
    assert same_value(name, expected_value, read_value) is equal


@pytest.mark.parametrize(
    ("pairs_name", "name", "counts"),
    [
        ("equal", "title", (1, 0, 0)),
        ("different", "title", (0, 1, 1)),
        ("read_only", "end_date", (0, 1, 0)),
        ("expected_only", "title", (0, 0, 1)),
        ("missing_record", "title", (0, 0, 1)),
        ("wrong_type", "title", (0, 1, 1)),
        ("none_with_record", "title", (0, 1, 0)),
    ],
)
def test_counting_rules_exact(pairs_name: str, name: str, counts: tuple[int, int, int]) -> None:
    pair = _pair(pairs_name)
    assert _counts(_row(evaluate([pair]), name)) == counts


def _pair(case: str) -> DocumentPair:
    cases = {
        "equal": (
            expected(CONTRACT, TUNING, exp("title", "A")),
            record(CONTRACT, read("title", "A")),
        ),
        "different": (
            expected(CONTRACT, TUNING, exp("title", "A")),
            record(CONTRACT, read("title", "B")),
        ),
        "read_only": (
            expected(CONTRACT, TUNING),
            record(CONTRACT, read("end_date", date(2026, 1, 1))),
        ),
        "expected_only": (expected(CONTRACT, TUNING, exp("title", "A")), record(CONTRACT)),
        "missing_record": (expected(CONTRACT, TUNING, exp("title", "A")), None),
        "wrong_type": (
            expected(CONTRACT, TUNING, exp("title", "A")),
            record(INVOICE, read("title", "A")),
        ),
        "none_with_record": (expected(None, TUNING), record(CONTRACT, read("title", "A"))),
    }
    return cases[case]


def test_missing_record_counts_every_expected_field_as_missed() -> None:
    doc = expected(CONTRACT, TUNING, exp("title", "A"), exp("party_name", "P", 1))
    row = _counts(_row(evaluate([(doc, None)]), "party_name"))
    assert row == (0, 0, 1)
    assert _counts(_group_total(evaluate([(doc, None)]))) == (0, 0, 2)


def test_wrong_record_fields_count_as_false_positives() -> None:
    doc = expected(CONTRACT, TUNING, exp("title", "A"))
    wrong = record(INVOICE, read("title", "A"), read("total", Decimal("5")))
    total = _group_total(evaluate([(doc, wrong)]))
    assert (total.score.tp, total.score.fp, total.score.fn) == (0, 2, 1)


def test_none_document_with_nothing_read_counts_nothing() -> None:
    evaluation = evaluate([(expected(None, TUNING), None)])
    assert evaluation.fields == ()
    assert evaluation.types == ()


def test_expected_none_document_cannot_hold_fields() -> None:
    with pytest.raises(ValueError):
        expected(None, TUNING, exp("title", "A"))


def test_sure_scores_apart_from_all_scores() -> None:
    doc = expected(
        CONTRACT,
        TUNING,
        exp("title", "A"),
        exp("end_date", date(2026, 1, 1)),
        exp("party_name", "P"),
        exp("contract_number", "HD-1"),
        exp("signing_date", date(2026, 2, 2)),
    )
    item = record(
        CONTRACT,
        read("title", "A"),
        read("end_date", date(2026, 1, 1)),
        read("party_name", "P", level=FieldLevel.CHECK),
        read("contract_number", "HD-2", level=FieldLevel.CHECK),
        read("signing_date", date(2026, 9, 9)),
    )
    total = _group_total(evaluate([(doc, item)]))
    assert (total.score.tp, total.score.fp, total.score.fn) == (3, 2, 2)
    assert total.precision == pytest.approx(0.6)
    assert (total.sure_tp, total.sure_fp) == (2, 1)
    assert total.sure_precision == pytest.approx(2 / 3)
    assert total.sure_share == pytest.approx(0.6)


def test_correction_does_not_improve_the_score() -> None:
    doc = expected(CONTRACT, TUNING, exp("title", "A"))
    item = record(CONTRACT, read("title", "B", answer=corrected("A")))
    row = _row(evaluate([(doc, item)]), "title")
    assert _counts(row) == (0, 1, 1)
    assert row.precision == 0.0


def test_rates_with_zero_denominator_are_none() -> None:
    evaluation = evaluate([(expected(CONTRACT, TUNING, exp("title", "A")), None)])
    row = _row(evaluation, "title")
    assert row.precision is None
    assert row.recall == 0.0
    assert row.sure_precision is None
    assert row.sure_share is None
    contract = next(item for item in evaluation.types if item.doc_type is CONTRACT)
    assert contract.precision is None
    assert contract.recall == 0.0


def test_groups_are_never_merged() -> None:
    pairs = [
        (expected(CONTRACT, TUNING, exp("title", "A")), record(CONTRACT, read("title", "A"))),
        (expected(CONTRACT, HELD_OUT, exp("title", "A")), record(CONTRACT, read("title", "B"))),
    ]
    evaluation = evaluate(pairs)
    assert _counts(_row(evaluation, "title", TUNING)) == (1, 0, 0)
    assert _counts(_row(evaluation, "title", HELD_OUT)) == (0, 1, 1)
    assert _counts(_group_total(evaluation, TUNING)) == (1, 0, 0)
    assert _counts(_group_total(evaluation, HELD_OUT)) == (0, 1, 1)


def test_look_alike_counts_against_type_precision() -> None:
    pairs = [
        (expected(CONTRACT, TUNING, exp("title", "A")), record(CONTRACT, read("title", "A"))),
        (expected(None, TUNING), record(INVOICE, read("total", Decimal("5")))),
    ]
    evaluation = evaluate(pairs)
    invoice = next(item for item in evaluation.types if item.doc_type is INVOICE)
    assert (invoice.expected, invoice.read, invoice.right) == (0, 1, 0)
    assert invoice.precision == 0.0
    assert invoice.recall is None
    contract = next(item for item in evaluation.types if item.doc_type is CONTRACT)
    assert (contract.expected, contract.read, contract.right) == (1, 1, 1)
    assert contract.precision == 1.0
    documents = [item for item in evaluation.documents if item.group == TUNING]
    assert [item.documents for item in documents] == [2]


def test_generator_input_streams() -> None:
    pairs = (
        (expected(CONTRACT, TUNING, exp("title", "A")), record(CONTRACT, read("title", "A")))
        for _ in range(3)
    )
    assert _counts(_group_total(evaluate(pairs))) == (3, 0, 0)


def test_rows_are_sorted_by_name() -> None:
    doc = expected(CONTRACT, TUNING, exp("title", "A"), exp("end_date", date(2026, 1, 1)))
    item = record(CONTRACT, read("title", "A"), read("end_date", date(2026, 1, 1)))
    names = [row.score.name for row in evaluate([(doc, item)]).fields]
    assert names == sorted(names)


def test_generated_contracts_score_exactly(tmp_path: Path) -> None:
    contracts = generate_contracts(tmp_path, per_family=1, scans_per_family=0)
    truths = [truth for _, truth in iter_fields(contracts.root)]
    total_fields = sum(len(truth.fields) for truth in truths)
    assert total_fields > 0
    clean = evaluate((to_expected(truth), to_record(truth)) for truth in truths)
    for row in (*clean.fields, *clean.totals, *clean.group_totals):
        assert (row.score.fp, row.score.fn) == (0, 0)
        assert row.precision in (None, 1.0)
        assert row.recall in (None, 1.0)
    pairs = _damaged_pairs(truths)
    damaged = evaluate(pairs)
    tp = sum(row.score.tp for row in damaged.group_totals)
    fp = sum(row.score.fp for row in damaged.group_totals)
    fn = sum(row.score.fn for row in damaged.group_totals)
    assert (tp, fp, fn) == (total_fields - 2, 2, 2)


def _damaged_pairs(truths: list[FieldTruth]) -> list[DocumentPair]:
    """Every truth read exactly, except one wrong value, one dropped field and one invented."""
    target = next(
        truth for truth in truths if truth.doc_type is CONTRACT and len(truth.fields) >= 2
    )
    keys = {(item.name, item.index) for item in target.fields}
    invented_name = next(
        name for name, kind in FIELD_KINDS.items() if kind == "text" and (name, 0) not in keys
    )
    # The second field is dropped; the first is read wrong; an invented field is added.
    first, _dropped, *others = target.fields
    items = [read(first.name, different(first.value), first.index)]
    items += [read(item.name, item.value, item.index) for item in others]
    items.append(read(invented_name, "SAI", 0))
    damaged = record(CONTRACT, *items)
    return [
        (to_expected(truth), damaged if truth is target else to_record(truth)) for truth in truths
    ]
