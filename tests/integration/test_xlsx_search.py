""".xlsx files index and search end to end (M7-T01).

A generated workbook set is indexed by the real ``IndexingService`` (default registry, so the
XLSX plugin is registered by the composition root) and searched through ``SearchService``. The
golden list in ``tests/fixtures/golden/generated.toml`` must reach full recall and page accuracy
with no must-not hits. Tests write only under ``tmp_path``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.accuracy.golden import load_golden
from docsearch.accuracy.runner import Targets, evaluate, run_search
from docsearch.domain.enums import FileKind
from docsearch_testkit.xlsx_gen import generate_xlsx_set
from tests.accuracy.golden_support import Harness, build_harness, verdict_summary

REPO_ROOT = Path(__file__).resolve().parents[2]
GOLDEN = REPO_ROOT / "tests" / "fixtures" / "golden" / "generated.toml"
SET_FILES = 3
LONG_FILE = "02_danh_sach_dai.xlsx"
HIDDEN_PHRASE = "bí mật ẩn một"


@pytest.fixture(scope="module")
def xlsx_index(tmp_path_factory: pytest.TempPathFactory) -> Harness:
    """Generated .xlsx set indexed once for the module, with its golden queries."""
    base = tmp_path_factory.mktemp("xlsx-search")
    root = base / "xlsx_set"
    generate_xlsx_set(root, seed=1)
    return build_harness(root, base / "index.db", load_golden(GOLDEN))


def test_golden_list_reaches_full_recall_and_page_accuracy(xlsx_index: Harness) -> None:
    run = run_search(xlsx_index.queries, xlsx_index.searcher)
    verdicts = evaluate(run, None, xlsx_index.completeness, Targets())

    assert len(xlsx_index.queries) >= 5
    assert not run.errors, [error.query_id for error in run.errors]
    assert run.overall.recall == 1.0, verdict_summary(run)
    assert run.overall.page_accuracy == 1.0, verdict_summary(run)
    assert run.overall.must_not_violations == 0
    assert xlsx_index.completeness.silent_skips == ()
    assert all(verdict.passed for verdict in verdicts), [v.name for v in verdicts]


def test_every_xlsx_file_is_indexed(xlsx_index: Harness) -> None:
    completeness = xlsx_index.completeness

    assert completeness.total == len(xlsx_index.files) == SET_FILES
    assert completeness.indexed == SET_FILES
    assert completeness.failed == 0


def test_sheet_word_is_found_as_a_sheet_unit(xlsx_index: Harness) -> None:
    hits = xlsx_index.service.search("kho binh duong").hits

    assert hits
    assert {hit.file_path.name for hit in hits} == {LONG_FILE}
    assert {hit.kind for hit in hits} == {FileKind.XLSX}
    assert {hit.unit_label for hit in hits} == {"sheet"}
    assert {hit.unit_number for hit in hits} == {1}


def test_hidden_sheet_text_is_not_searchable(xlsx_index: Harness) -> None:
    result = xlsx_index.service.search(HIDDEN_PHRASE)

    assert result.total == 0
