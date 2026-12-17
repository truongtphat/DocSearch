"""Accuracy of the e-invoice reader and checks (M13-T13).

On the synthetic set every field of every good and broken invoice is read exactly (precision and
recall 1.0), every broken invoice raises exactly its expected rule, and every file ends with its
expected outcome: nothing is skipped. The metrics are also checked on tiny hand-made pairs. The
owner's folder (``DOCSEARCH_REAL_DATA/einvoice``) is surveyed with counts only; its spot-check
sheet goes to ``reports/real/`` and is never committed.
"""

from __future__ import annotations

import json
import os
from datetime import date
from pathlib import Path
from typing import Final

import pytest

from docsearch.accuracy.einvoice_eval import FieldReport, field_report
from docsearch.accuracy.einvoice_fields import FieldScore, field_key, tally
from docsearch.accuracy.einvoice_flags import FlagReport, Pair, flag_report
from docsearch.accuracy.einvoice_observe import (
    OUTCOME_INVOICE,
    OUTCOMES,
    Expectation,
    Observation,
    Observer,
)
from docsearch.accuracy.einvoice_real import (
    SAMPLE_SIZE,
    spotcheck_markdown,
    survey_folder,
    survey_markdown,
)
from docsearch.accuracy.einvoice_report import write_einvoice_report
from docsearch.invoices.checks import builtin_check_registry
from docsearch_testkit.einvoice_gen import EInvoiceSet, generate_einvoices
from docsearch_testkit.einvoice_truth import read_truth
from tests.accuracy.golden_support import REAL_ENV, REAL_REPORT_DIR

SYNTHETIC_BULK: Final = 5
REAL_SUBFOLDER: Final = "einvoice"
GOOD_GROUPS: Final = ("good", "broken", "bulk")
CHECK_CODES: Final = builtin_check_registry().codes()


@pytest.fixture(scope="module")
def dataset(tmp_path_factory: pytest.TempPathFactory) -> EInvoiceSet:
    """The synthetic set with a few bulk invoices, written once for the module."""
    return generate_einvoices(tmp_path_factory.mktemp("einvoice_set"), count=SYNTHETIC_BULK)


@pytest.fixture(scope="module")
def pairs(dataset: EInvoiceSet) -> tuple[Pair, ...]:
    """(expectation, observation) for every file of the set; truth comes from the sidecars."""
    observer = Observer(date.today())
    out: list[Pair] = []
    for item in dataset.files:
        path = dataset.root / item.path
        entry = read_truth(path.with_name(f"{path.name}.truth.json"))
        expectation = Expectation(item.group, item.expected, item.expected_flags, entry.invoice)
        out.append((expectation, observer.observe(path)))
    return tuple(out)


@pytest.fixture(scope="module")
def fields(pairs: tuple[Pair, ...]) -> FieldReport:
    return field_report(pairs)


@pytest.fixture(scope="module")
def flags(pairs: tuple[Pair, ...]) -> FlagReport:
    return flag_report(pairs, CHECK_CODES)


def test_every_file_ends_with_its_expected_outcome(
    dataset: EInvoiceSet, fields: FieldReport
) -> None:
    assert fields.total == len(dataset.files)
    assert sum(row.count for row in fields.files) == len(dataset.files)
    assert fields.mismatches == 0
    assert all(row.outcome in OUTCOMES for row in fields.files)


def test_bad_files_are_refused_or_recorded_with_a_reason(fields: FieldReport) -> None:
    bad_rows = [row for row in fields.files if row.group == "bad"]
    assert sum(row.count for row in bad_rows) > 0
    assert all(row.outcome == row.expected for row in bad_rows)
    refused = [row for row in bad_rows if row.outcome != "not_invoice"]
    assert all(row.reason for row in refused)


def test_every_field_is_read_exactly(fields: FieldReport) -> None:
    assert fields.fields, "no field was scored"
    for item in fields.fields:
        assert item.fp == 0, item.name
        assert item.fn == 0, item.name
        assert item.precision == 1.0, item.name
        assert item.recall == 1.0, item.name


def test_flags_are_exact_on_every_invoice(dataset: EInvoiceSet, flags: FlagReport) -> None:
    checked = sum(1 for item in dataset.files if item.group in GOOD_GROUPS)
    assert flags.checked == checked
    assert flags.exact == checked
    for row in flags.rows:
        assert row.missed == 0, row.code
        assert row.false_alarms == 0, row.code


def test_each_broken_file_expects_exactly_one_flag(dataset: EInvoiceSet) -> None:
    broken = [item for item in dataset.files if item.group == "broken"]
    assert broken
    assert all(len(item.expected_flags) == 1 for item in broken)


def test_report_files_hold_numbers_only(
    tmp_path: Path, dataset: EInvoiceSet, fields: FieldReport, flags: FlagReport
) -> None:
    target = tmp_path / "einvoice.md"
    write_einvoice_report(target, fields, flags)

    markdown = target.read_text(encoding="utf-8")
    payload = json.loads(target.with_suffix(".json").read_text(encoding="utf-8"))
    assert str(dataset.root) not in markdown
    assert payload["files_total"] == len(dataset.files)
    assert payload["outcome_mismatches"] == 0
    assert payload["invoices_exact"] == payload["invoices_checked"]


def test_tally_counts_a_wrong_value_as_one_false_positive_and_one_miss() -> None:
    (score,) = tally([({"total": "100"}, {"total": "120"})])

    assert (score.tp, score.fp, score.fn) == (0, 1, 1)
    assert score.precision == 0.0
    assert score.recall == 0.0


def test_tally_counts_a_missing_read_value_as_a_miss_only() -> None:
    (score,) = tally([({}, {"seller.tax_code": "0100000001"})])

    assert (score.tp, score.fp, score.fn) == (0, 0, 1)
    assert score.precision == 1.0
    assert score.recall == 0.0


def test_tally_counts_an_invented_value_as_a_false_positive_only() -> None:
    (score,) = tally([({"buyer.address": "Hà Nội"}, {})])

    assert (score.tp, score.fp, score.fn) == (0, 1, 0)
    assert score.precision == 0.0
    assert score.recall == 1.0


def test_tally_of_equal_values_is_perfect_and_sorted_by_name() -> None:
    scores = tally([({"b": "1", "a": "2"}, {"b": "1", "a": "2"})])

    assert [item.name for item in scores] == ["a", "b"]
    assert all(item.precision == 1.0 and item.recall == 1.0 for item in scores)


def test_positions_are_dropped_in_the_aggregate_name() -> None:
    assert field_key("line.2.name") == "line.name"
    assert field_key("rate.1.vat_amount") == "rate.vat_amount"
    assert field_key("seller.tax_code") == "seller.tax_code"


def test_empty_field_has_no_error_rate() -> None:
    empty = FieldScore(name="x", tp=0, fp=0, fn=0)

    assert empty.precision == 1.0
    assert empty.recall == 1.0


def test_flag_table_counts_misses_and_false_alarms() -> None:
    expectation = Expectation("broken", "invoice", ("tax_code",), None)
    pairs = [
        (expectation, Observation(OUTCOME_INVOICE, "", None, ())),
        (
            Expectation("good", "invoice", (), None),
            Observation(OUTCOME_INVOICE, "", None, ("total",)),
        ),
    ]

    report = flag_report(pairs, ("tax_code", "total"))

    rows = {row.code: row for row in report.rows}
    assert (rows["tax_code"].expected, rows["tax_code"].missed) == (1, 1)
    assert (rows["total"].raised, rows["total"].false_alarms) == (1, 1)
    assert (report.checked, report.exact) == (2, 0)


def test_flag_report_ignores_files_that_are_not_invoices() -> None:
    pairs = [
        (Expectation("bad", "xml_unsafe", (), None), Observation("xml_unsafe", "dtd", None, ()))
    ]

    report = flag_report(pairs, CHECK_CODES)

    assert report.checked == 0
    assert all(row.missed == 0 and row.false_alarms == 0 for row in report.rows)


def test_field_report_counts_a_refused_file_as_all_fields_missed(dataset: EInvoiceSet) -> None:
    good = next(item for item in dataset.files if item.group == "good")
    path = dataset.root / good.path
    truth = read_truth(path.with_name(f"{path.name}.truth.json")).invoice
    refused = (
        Expectation("good", "invoice", (), truth),
        Observation("einvoice_invalid", "x", None, ()),
    )

    report = field_report([refused])

    assert report.mismatches == 1
    assert all(item.tp == 0 and item.recall == 0.0 for item in report.fields)


def test_survey_counts_the_synthetic_folder_without_skips(
    dataset: EInvoiceSet, pairs: tuple[Pair, ...]
) -> None:
    result = survey_folder(dataset.root, Observer(date.today()))
    report = result.report

    assert report.seen == len(dataset.files)
    assert report.read + report.not_invoice + report.failed == report.seen
    assert report.unaccounted == 0
    assert report.read == sum(1 for exp, _obs in pairs if exp.expected == OUTCOME_INVOICE)
    assert len(result.sample) == min(SAMPLE_SIZE, report.read)


def test_survey_and_spotcheck_sheets_hold_no_folder_path(dataset: EInvoiceSet) -> None:
    result = survey_folder(dataset.root, Observer(date.today()))

    survey_text = survey_markdown(result.report)
    sheet = spotcheck_markdown(result.sample)

    assert str(dataset.root) not in survey_text
    assert str(dataset.root) not in sheet
    assert sheet.count("\n| ") == len(result.sample) + 1
    assert "Owner check" in sheet


def _real_folder() -> Path:
    value = os.environ.get(REAL_ENV)
    if not value:
        pytest.skip(f"{REAL_ENV} is not set; owner's samples are not available")
    folder = Path(value) / REAL_SUBFOLDER
    if not folder.is_dir():
        pytest.skip(f"no {REAL_SUBFOLDER} folder in {REAL_ENV}")
    return folder


@pytest.mark.real_data
def test_real_einvoice_folder_is_counted_and_spot_checked() -> None:
    folder = _real_folder()
    result = survey_folder(folder, Observer(date.today()))
    report = result.report

    REAL_REPORT_DIR.mkdir(parents=True, exist_ok=True)
    (REAL_REPORT_DIR / "einvoice_survey.md").write_text(
        survey_markdown(report), encoding="utf-8", newline="\n"
    )
    (REAL_REPORT_DIR / "einvoice_spotcheck.md").write_text(
        spotcheck_markdown(result.sample), encoding="utf-8", newline="\n"
    )
    assert report.unaccounted == 0, "every XML file must be read, not-invoice or failed"
    assert report.read + report.not_invoice + report.failed == report.seen
    assert len(result.sample) == min(SAMPLE_SIZE, report.read)
    assert all(outcome in OUTCOMES for outcome, _reason, _count in report.outcomes)
