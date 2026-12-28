"""Field accuracy of the contract reader on the owner's checked contracts (M15-T16, real data).

``$DOCSEARCH_REAL_DATA/fields.xlsx`` is the owner's check sheet: the checked rows give the expected
fields, the folder holds the files. Each checked file is read as ``test_contract_fields`` reads
them, in four worker processes so that OCR runs side by side, then scored with ``evaluate``. The
report goes to a temporary folder. The output holds counts only: never a file name, a value or a
page text. A worker that fails shows only the class name of its exception.

The second test (no marker) builds a sheet from one generated contract and runs the same
function on it, which proves the counts without real data.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest
from openpyxl import load_workbook

from docsearch.accuracy.field_eval import ExpectedDocument, evaluate
from docsearch.accuracy.field_eval_result import FieldEvaluation, FieldRow
from docsearch.accuracy.field_report import write_field_report
from docsearch.accuracy.field_sheet import SheetDocument, read_sheet, write_sheet
from docsearch.domain.document_fields import DocumentRecord, DocumentType, RecordSource
from docsearch.fields.base import DocumentReaderRegistry
from docsearch.fields.contracts import ContractReader
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.field_truth import FieldTruth, Split, iter_fields
from tests.accuracy.field_sheet_support import set_document
from tests.accuracy.field_support import to_expected, to_record
from tests.accuracy.test_contract_fields import _document
from tests.integration.ocr_support import skip_without_tesseract

REAL_ENV: Final = "DOCSEARCH_REAL_DATA"
SHEET_NAME: Final = "fields.xlsx"
WORKERS: Final = 4
SURE_PRECISION_FLOOR: Final = 0.95
ONE_WORKER: Final = 1
SEED: Final = 16
REPORT_NAME: Final = "field_report.md"


@dataclass(frozen=True, slots=True)
class _Read:
    """What one worker gives back: the record, or only the class name of its failure."""

    record: DocumentRecord | None
    failure: str | None


def _read_one(job: tuple[str, RecordSource]) -> _Read:
    """Read one file with the contract reader (top level, so that a worker process can run it)."""
    path, source = job
    try:
        doc = _document(Path(path), source)
        return _Read(DocumentReaderRegistry((ContractReader(),)).read_document(doc), None)
    except (
        Exception
    ) as exc:  # the file's failure is recorded by class name; the message may hold text
        return _Read(None, type(exc).__name__)


def _read_all(
    root: Path, expected: Sequence[tuple[str, ExpectedDocument]], workers: int
) -> list[_Read]:
    jobs = [(str(root / file), item.source) for file, item in expected]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(_read_one, jobs, chunksize=1))


def _print_row(row: FieldRow) -> None:
    source = "all" if row.source is None else row.source.value
    print(
        f"REAL source={source} tp={row.score.tp} fp={row.score.fp} fn={row.score.fn} "
        f"sure_right={row.sure_tp} sure_wrong={row.sure_fp}"
    )


def _print_counts(evaluation: FieldEvaluation, reads: Sequence[_Read]) -> None:
    print(f"REAL documents={len(reads)} without_record={sum(1 for r in reads if r.record is None)}")
    failures = Counter(item.failure for item in reads if item.failure is not None)
    for name, count in sorted(failures.items()):
        print(f"REAL failure={name} documents={count}")
    for row in evaluation.totals:
        _print_row(row)


def score_checked_sheet(
    sheet: Path, root: Path, report_dir: Path, *, workers: int = WORKERS
) -> FieldEvaluation:
    """Read every checked file of ``sheet`` under ``root`` and score it; prints counts only."""
    expected = read_sheet(sheet)
    reads = _read_all(root, expected, workers)
    pairs = [(item, read.record) for (_, item), read in zip(expected, reads, strict=True)]
    evaluation = evaluate(pairs)
    write_field_report(report_dir / REPORT_NAME, evaluation, title="Owner's checked contracts")
    _print_counts(evaluation, reads)
    return evaluation


@pytest.mark.slow
@pytest.mark.ocr
@pytest.mark.real_data
def test_owner_checked_contracts_sure_precision(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    value = os.environ.get(REAL_ENV)
    if not value:
        pytest.skip(f"{REAL_ENV} is not set; owner's samples are not available")
    root = Path(value)
    sheet = root / SHEET_NAME
    if not sheet.is_file():
        pytest.skip(f"{SHEET_NAME} is not in the owner's folder yet")
    skip_without_tesseract()
    monkeypatch.setenv("OMP_THREAD_LIMIT", str(ONE_WORKER))
    evaluation = score_checked_sheet(sheet, root, tmp_path)
    group = evaluation.group_totals
    precision = group[0].sure_precision if group else None
    assert precision is not None
    assert precision >= SURE_PRECISION_FLOOR


def _checked_contract(root: Path) -> FieldTruth:
    """The first text contract of the generated tuning set."""
    generate_contracts(root, seed=SEED, per_family=1, scans_per_family=0, splits=(Split.TUNING,))
    for _, truth in iter_fields(root):
        if truth.doc_type is DocumentType.CONTRACT and truth.source is RecordSource.TEXT:
            return truth
    raise AssertionError("no generated text contract in the tuning set")


def _sheet_for(folder: Path, truth: FieldTruth) -> Path:
    """A sheet with the truth as the owner would check it: contract checked, every field right."""
    target = folder / SHEET_NAME
    names = tuple(dict.fromkeys(item.name for item in truth.fields))
    write_sheet(target, [SheetDocument(truth.file, truth.source, to_record(truth))], names)
    set_document(target, truth.file, "contract", "yes")
    workbook = load_workbook(target)
    fields = workbook["Fields"]
    for row in range(2, fields.max_row + 1):
        if fields.cell(row=row, column=1).value == truth.file:
            fields.cell(row=row, column=7).value = "yes"
    workbook.save(target)
    return target


def test_scoring_counts_a_generated_contract_and_prints_no_text(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = tmp_path / "set"
    truth = _checked_contract(root)
    sheet = _sheet_for(tmp_path, truth)
    report_dir = tmp_path / "report"
    report_dir.mkdir()
    monkeypatch.setenv("OMP_THREAD_LIMIT", str(ONE_WORKER))
    capsys.readouterr()

    evaluation = score_checked_sheet(sheet, root, report_dir, workers=ONE_WORKER)

    printed = capsys.readouterr().out
    direct = evaluate([(to_expected(truth), _read_in_process(root / truth.file, truth))])
    assert [row.score for row in evaluation.totals] == [row.score for row in direct.totals]
    assert [row.sure_tp for row in evaluation.totals] == [row.sure_tp for row in direct.totals]
    assert truth.file not in printed
    assert all(str(item.value) not in printed for item in truth.fields if len(str(item.value)) >= 4)
    assert (report_dir / REPORT_NAME).is_file()


def _read_in_process(path: Path, truth: FieldTruth) -> DocumentRecord | None:
    """The record the worker gives for ``path``, read here for the comparison."""
    return _read_one((str(path), truth.source)).record
