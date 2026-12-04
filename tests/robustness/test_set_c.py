"""Set C robustness (M3-T12): every edge-case file is indexed or recorded with its reason.

The generated set (``docsearch_testkit.edge_cases``) goes through the real indexing service
(pass 1) and pass 2. Scanned pages use the fake OCR engine, except in the ``ocr`` test, which
runs the real Tesseract pool. Completeness must be 100% with zero silent skips, and a second
run must change nothing.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch_testkit.edge_cases import BIG_PAGES, SCANNED_LINE, EdgeCase, generate_set_c
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock, FakeEngine, skip_without_tesseract
from tests.robustness.set_c_support import (
    assert_every_case,
    assert_page_read_by_ocr,
    case_in,
    held_locks,
    run_fake,
    run_real,
    snapshot,
)

FAST_PAGES = 60


def _generate(tmp_path: Path, big_pages: int) -> tuple[Path, Path, list[EdgeCase]]:
    root = tmp_path / "set_c"
    cases = generate_set_c(root, big_pages=big_pages)
    return root, tmp_path / "index.db", cases


def test_every_edge_case_is_indexed_or_failed_with_its_reason(tmp_path: Path) -> None:
    root, db, cases = _generate(tmp_path, FAST_PAGES)
    assert cases, "the generator produced no cases"

    with held_locks(cases):
        run_fake(root, db, FakeEngine(), FakeClock(T0))

    assert_every_case(db, root, cases)


def test_second_run_changes_nothing(tmp_path: Path) -> None:
    root, db, cases = _generate(tmp_path, FAST_PAGES)
    engine = FakeEngine()
    clock = FakeClock(T0)
    with held_locks(cases):
        run_fake(root, db, engine, clock)
        before = snapshot(db, cases)
        ocr_calls = len(engine.calls)

        run_fake(root, db, engine, clock)

    assert snapshot(db, cases) == before
    assert len(engine.calls) == ocr_calls, "a page was OCR-ed again"
    assert_every_case(db, root, cases)


def test_duplicate_copies_are_both_indexed(tmp_path: Path) -> None:
    """Documented behaviour: the index does not de-duplicate; each path is its own file."""
    root, db, cases = _generate(tmp_path, FAST_PAGES)
    with held_locks(cases):
        run_fake(root, db, FakeEngine(), FakeClock(T0))

    duplicates = [case for case in cases if case.path.parent.name in {"duplicates", "copy"}]
    assert len(duplicates) == 2
    assert all(case.expected == "indexed" for case in duplicates)
    assert_every_case(db, root, cases)


@pytest.mark.slow
def test_full_size_set_with_a_thousand_page_file(tmp_path: Path) -> None:
    root, db, cases = _generate(tmp_path, BIG_PAGES)
    with held_locks(cases):
        run_fake(root, db, FakeEngine(), FakeClock(T0))

    assert_every_case(db, root, cases)
    big = case_in(cases, "big_pages")
    assert big.pages == BIG_PAGES


@pytest.mark.ocr
def test_real_tesseract_reads_the_scanned_cases_of_set_c(tmp_path: Path) -> None:
    skip_without_tesseract()
    root, db, cases = _generate(tmp_path, FAST_PAGES)

    with held_locks(cases):
        run_real(root, db, FakeClock(T0))

    assert_every_case(db, root, cases)
    assert_page_read_by_ocr(db, case_in(cases, "mixed"), 2, expected_line=SCANNED_LINE)
    assert_page_read_by_ocr(db, case_in(cases, "blank_scan"), 1, expected_line=None)
