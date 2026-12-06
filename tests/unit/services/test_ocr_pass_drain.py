# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Pass 2 waits for results still in transit before it re-queues a lost job (M8-T18, D-040).

A fake pool holds each result back for a few polls after the queue shows drained, which is
what a real worker does between marking its job ``done`` and the parent receiving the result.
The sleep is injected and recorded, so the grace period is measured without real waiting.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from docsearch.domain.enums import FileState
from docsearch.domain.models import JobCounts
from docsearch.extractors.base import ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.jobs.queue import OcrJobQueue
from docsearch.jobs.worker_proc import OcrPageResult
from docsearch.jobs.workers import PoolProgress
from docsearch.services.indexing_pages import make_page_builder
from docsearch.services.ocr_grace import RESULT_GRACE_SECONDS
from docsearch.services.ocr_pass import POLL_SECONDS, OcrPass, OcrPassCounts, OcrPool
from docsearch.text import languages
from tests.integration.indexing_support import T0
from tests.integration.ocr_support import FakeClock, FakeEngine, FakeOcrPool, write_layout_pdf
from tests.integration.pass_two_support import (
    DOC,
    fake_pool,
    index_once,
    queue_counts_of,
    record_of,
    settings_for,
)


@dataclass
class HeldPool:
    """Wraps a fake pool; each result is delivered only ``delay_polls`` polls after it was made."""

    inner: FakeOcrPool
    delay_polls: int
    polls: int = 0
    held: list[tuple[int, OcrPageResult]] = field(default_factory=list)

    def start(self) -> None:
        self.inner.start()

    def close(self) -> None:
        self.inner.close()

    def progress(self) -> PoolProgress:
        return self.inner.progress()

    def poll_results(self) -> Iterator[OcrPageResult]:
        self.polls += 1
        for result in self.inner.poll_results():
            self.held.append((self.polls + self.delay_polls, result))
        ready = [result for due, result in self.held if due <= self.polls]
        self.held = [(due, result) for due, result in self.held if due > self.polls]
        yield from ready


@pytest.fixture
def root(tmp_path: Path) -> Path:
    folder = tmp_path / "source"
    folder.mkdir()
    return folder


@pytest.fixture
def db(tmp_path: Path) -> Path:
    return tmp_path / "index.db"


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock(T0)


@pytest.fixture
def engine() -> FakeEngine:
    return FakeEngine()


def drain_pass(
    db: Path,
    settings_root: Path,
    clock: FakeClock,
    pool: OcrPool,
    sleep: Callable[[float], None],
) -> OcrPass:
    """Pass 2 with ``pool`` as its only pool and a recording sleep."""
    settings = settings_for(settings_root)
    packs = languages.builtin_registry().enabled(settings.languages)
    return OcrPass(
        settings,
        connect=lambda: open_migrated_index(db),
        queue_factory=lambda conn: OcrJobQueue(conn, clock),
        pool_factory=lambda _ocr: pool,
        packs=packs,
        builder=make_page_builder(packs),
        registry=ExtractorRegistry([PdfExtractor()]),
        clock=clock,
        sleep=sleep,
    )


def test_result_in_transit_is_stored_once_and_nothing_is_requeued(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    write_layout_pdf(root / DOC, [None, None])
    index_once(db, settings_for(root))
    sleeps: list[float] = []
    pool = HeldPool(fake_pool(db, engine, clock), delay_polls=2)

    counts = drain_pass(db, root, clock, pool, sleeps.append).run()

    assert engine.pages_called(DOC) == [1, 2], "no page is read a second time"
    assert counts.pages_stored == counts.enqueued == 2
    assert counts.files_complete == 1
    assert queue_counts_of(db, clock) == JobCounts(pending=0, running=0, done=2, failed=0)
    assert record_of(db, root / DOC).state is FileState.COMPLETE
    assert sum(sleeps) >= RESULT_GRACE_SECONDS - 1e-9, "the pass did not wait for the grace"


def test_result_that_never_arrives_is_requeued_after_the_grace(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    write_layout_pdf(root / DOC, [None, None])
    index_once(db, settings_for(root))
    sleeps: list[tuple[int, float]] = []
    pool = fake_pool(db, engine, clock, lose={(DOC, 2): 1})

    counts = drain_pass(
        db, root, clock, pool, lambda seconds: sleeps.append((len(engine.calls), seconds))
    ).run()

    assert engine.pages_called(DOC) == [1, 2, 2], "the lost page is read again once"
    assert counts.pages_stored == 2
    assert record_of(db, root / DOC).state is FileState.COMPLETE
    before_requeue = sum(seconds for calls, seconds in sleeps if calls == 2)
    assert RESULT_GRACE_SECONDS - 1e-9 <= before_requeue < RESULT_GRACE_SECONDS + 2 * POLL_SECONDS


def test_no_grace_wait_while_the_queue_is_busy(
    root: Path, db: Path, clock: FakeClock, engine: FakeEngine
) -> None:
    write_layout_pdf(root / DOC, [None])
    index_once(db, settings_for(root))
    sleeps: list[float] = []
    pool = fake_pool(db, engine, clock, workers_alive=0)

    counts = drain_pass(db, root, clock, pool, sleeps.append).run()

    assert counts == OcrPassCounts(enqueued=1, pages_stored=0, files_complete=0, files_failed=0)
    assert sleeps == [], "no worker is alive, so the pass does not wait"
