"""Helpers for the set C robustness test (M3-T12): run passes 1 and 2, then check every case.

Runs use the real ``IndexingService``, the real index and the real queue. The OCR pool is the
in-process fake, or the real Tesseract worker pool for the ``ocr`` test. No SQL lives here.
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
from pathlib import Path

from docsearch.accuracy.metrics import cer
from docsearch.domain.enums import FileState, RunKind, TextSource
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.workers import OcrWorkerPool
from docsearch.ocr.tesseract_engine import TesseractEngine
from docsearch.services.ocr_pass import OcrPass
from docsearch_testkit.edge_cases import EdgeCase
from tests._win_locks import byte_range_lock, lock_enforced
from tests.completeness_support import file_completeness
from tests.integration.indexing_support import failure_of, file_row
from tests.integration.ocr_support import FakeClock, FakeEngine
from tests.integration.pass_two_support import (
    fake_pool,
    ocr_pass_for,
    ocr_pass_with,
    pages_of,
    record_of,
    service_for,
    settings_for,
)

OCR_CER_LIMIT = 0.2


@dataclass(frozen=True)
class CaseState:
    """What the index holds for one case: the file row, its failure row and its pages."""

    file_state: str | None
    failure: str | None
    pages: tuple[tuple[int, str, str], ...]


def rel_of(case: EdgeCase, root: Path) -> str:
    return case.path.relative_to(root).as_posix()


def run_fake(root: Path, db: Path, engine: FakeEngine, clock: FakeClock) -> None:
    """Pass 1, then pass 2 with the fake engine (the pass runs inside ``service.run``)."""
    settings = settings_for(root)
    ocr = ocr_pass_for(db, settings, clock, fake_pool(db, engine, clock))
    service_for(db, settings, ocr).run(RunKind.MANUAL)


def run_real(root: Path, db: Path, clock: FakeClock) -> None:
    """Pass 1, then pass 2 with the real Tesseract worker pool (one worker)."""
    settings = settings_for(root)
    ocr: OcrPass = ocr_pass_with(
        db, settings, clock, lambda ocr: OcrWorkerPool(db, TesseractEngine.name, ocr, workers=1)
    )
    service_for(db, settings, ocr).run(RunKind.MANUAL)


@contextmanager
def held_locks(cases: Sequence[EdgeCase]) -> Iterator[None]:
    """Hold the Windows lock of every case that asks for one, for the whole run."""
    with ExitStack() as stack:
        for case in cases:
            if case.needs_lock:
                stack.enter_context(byte_range_lock(case.path))
                if not lock_enforced(case.path):
                    raise AssertionError("the byte-range lock is not enforced on this system")
        yield


def assert_every_case(db: Path, root: Path, cases: Sequence[EdgeCase]) -> None:
    """Each case is indexed (complete, with pages) or failed with its reason; none is skipped."""
    files = [rel_of(case, root) for case in cases]
    summary = file_completeness(root, db, files)
    failed_cases = [case for case in cases if case.expected == "failed"]
    assert summary.silent_skips == (), summary.silent_skips
    assert summary.total == len(cases)
    assert summary.indexed + summary.failed == summary.total
    assert summary.failed == len(failed_cases)
    for case in cases:
        if case.expected == "failed":
            recorded = failure_of(db, case.path).reason
            assert recorded is case.reason, (
                f"{case.path.name}: recorded {recorded}, want {case.reason}"
            )
        else:
            assert_indexed(db, case)


def assert_indexed(db: Path, case: EdgeCase) -> None:
    assert failure_row(db, case.path) is None, f"{case.path.name} is indexed and also failed"
    assert record_of(db, case.path).state is FileState.COMPLETE, case.path.name
    pages = pages_of(db, case.path)
    assert pages, f"{case.path.name} has no page rows"
    if case.pages is not None:
        assert len(pages) == case.pages, f"{case.path.name}: {len(pages)} pages"


def failure_row(db: Path, path: Path) -> str | None:
    conn = open_migrated_index(db)
    try:
        record = FailureRepository(conn).get(path)
    finally:
        conn.close()
    return None if record is None else str(record.reason)


def snapshot(db: Path, cases: Sequence[EdgeCase]) -> tuple[CaseState, ...]:
    """What the index holds for every case, without timestamps or ids."""
    states: list[CaseState] = []
    for case in cases:
        record = file_row(db, case.path)
        pages: tuple[tuple[int, str, str], ...] = ()
        if record is not None:
            pages = tuple(
                (p.number, p.text_original, str(p.source)) for p in pages_of(db, case.path)
            )
        states.append(
            CaseState(
                file_state=None if record is None else str(record.state),
                failure=failure_row(db, case.path),
                pages=pages,
            )
        )
    return tuple(states)


def case_in(cases: Sequence[EdgeCase], folder: str) -> EdgeCase:
    """The one case whose file sits in ``folder`` (a case folder name)."""
    matches = [case for case in cases if case.path.parent.name == folder]
    assert len(matches) == 1, f"expected one case in {folder!r}, found {len(matches)}"
    return matches[0]


def assert_page_read_by_ocr(
    db: Path, case: EdgeCase, page_number: int, *, expected_line: str | None
) -> None:
    """The page came from OCR; with ``expected_line`` the text is within the CER limit."""
    pages = {page.number: page for page in pages_of(db, case.path)}
    page = pages[page_number]
    assert page.source is TextSource.OCR, f"{case.path.name} page {page_number} was not OCR-ed"
    if expected_line is not None:
        assert cer(expected_line, page.text_original) < OCR_CER_LIMIT, page.text_original
