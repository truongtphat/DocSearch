"""Feature baseline, part 3 (M14-T23): preview, layout preview, incomplete-index banner, footer.

The preview and the banner run through their view models with fixed fakes whose rows and numbers
the test sets. The footer runs the shell view model over the real indexer process class with a fake
child process. Features are reached through ``baseline_locators``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import SearchHit
from docsearch.domain.preview import Highlight
from docsearch.domain.status import OcrProgress, StatusReport
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.background import run_now
from docsearch.services.daemon import DaemonState
from docsearch.services.preview import PagePreview
from tests.gui.baseline_locators import locate
from tests.gui.search_fakes import (
    DeferredRunner,
    FakeSearchService,
    FakeStatusSource,
    english_catalog,
    incomplete_report,
    sync_runner,
)

pytestmark = pytest.mark.gui


pytestmark = pytest.mark.gui


PreviewViewModel = locate("preview_vm")


ShellViewModel = locate("shell_vm")


SearchViewModel = locate("search_vm")


status_line = locate("footer_status_line")


FILE = Path("Contracts") / "hop-dong.pdf"


QUERY = "hop"


PNG = b"\x89PNG\r\n\x1a\n"


class PreviewFake:
    """Answers ``preview`` and ``matches_in_file`` from fixed tables; records the units asked."""

    def __init__(self, counts: dict[int, int], matches: Sequence[int], *, layout: bool) -> None:
        self.counts = counts
        self.matches = tuple(matches)
        self.layout = layout
        self.preview_calls: list[int] = []

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        self.preview_calls.append(unit_number)
        count = self.counts.get(unit_number, 0)
        boxes = tuple(Highlight(0.1, 0.1 * i, 0.2, 0.1 * i + 0.05) for i in range(count))
        return PagePreview(
            image_png=PNG, text=None, highlights=boxes, match_count=count, unit_count=3
        )

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return self.matches

    def needs_layout(self, file_path: Path) -> bool:
        return self.layout


def _hit(unit: int) -> SearchHit:
    return SearchHit(
        file_path=FILE,
        kind=FileKind.PDF,
        unit_label="page",
        unit_number=unit,
        snippet=QUERY,
        highlights=((0, 3),),
        source=TextSource.TEXT,
        ocr_confidence=None,
        score=1.0,
    )


def test_preview_navigation_and_page_match_numbers() -> None:
    # Units 1 and 3 match; unit 1 has two highlights, unit 3 has one.
    service = PreviewFake({1: 2, 3: 1}, matches=(1, 3), layout=False)
    vm = PreviewViewModel(service=service, runner=sync_runner)

    vm.show(_hit(1), QUERY)
    assert vm.position == (1, 2)
    assert vm.highlight == (1, 2)

    vm.next_match()
    assert vm.highlight == (2, 2)
    assert vm.position == (1, 2)

    vm.next_match()
    assert vm.position == (2, 2)
    assert vm.highlight == (1, 1)

    vm.previous_match()
    assert vm.position == (1, 2)
    assert vm.highlight == (2, 2)
    assert service.preview_calls == [1, 3, 1]


def test_word_layout_preview_waits_for_the_original_layout() -> None:
    service = PreviewFake({1: 1}, matches=(1,), layout=True)
    runner = DeferredRunner()
    vm = PreviewViewModel(service=service, runner=runner)

    vm.show(_hit(1), QUERY)
    assert vm.preparing is True
    while runner.jobs:
        runner.run_at(0)

    assert vm.preparing is False
    assert vm.current is not None
    assert vm.position == (1, 1)


# --- banner --------------------------------------------------------------------------------


def test_incomplete_index_banner_and_its_state() -> None:
    catalog = english_catalog()
    incomplete = SearchViewModel(
        service=FakeSearchService(total=3),
        status=FakeStatusSource(incomplete_report(pending_files=2)),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    incomplete.refresh_summary()

    assert incomplete.incomplete_count == 2
    banner = incomplete.incomplete_banner
    assert banner is not None
    assert "2" in banner

    complete = SearchViewModel(
        service=FakeSearchService(total=3),
        status=FakeStatusSource(),
        index_exists=lambda: True,
        catalog=catalog,
        runner=sync_runner,
    )
    complete.refresh_summary()
    assert complete.incomplete_count is None
    assert complete.incomplete_banner is None


# --- footer --------------------------------------------------------------------------------


@dataclass
class ControlledStatus:
    """A status source with the OCR pause switch; the controls set ``paused`` and log the call."""

    paused: bool = False
    calls: list[str] = field(default_factory=list)

    def snapshot(self) -> StatusReport:
        return StatusReport(indexed=True, ocr=OcrProgress(total=10, done=3, paused=self.paused))

    def pause_ocr(self) -> None:
        self.paused = True
        self.calls.append("pause")

    def resume_ocr(self) -> None:
        self.paused = False
        self.calls.append("resume")


class FakeHandle:
    """A child process that exits only when terminated."""

    def __init__(self) -> None:
        self.terminated = False

    def poll(self) -> int | None:
        return 1 if self.terminated else None

    def terminate(self) -> None:
        self.terminated = True


def _ticking_clock() -> Callable[[], float]:
    now = [0.0]

    def clock() -> float:
        now[0] += 1.0
        return now[0]

    return clock


def test_footer_status_and_controls() -> None:
    catalog = english_catalog()
    status = ControlledStatus()
    launched: list[FakeHandle] = []
    stops: list[bool] = []

    def launch(args: object) -> FakeHandle:
        handle = FakeHandle()
        launched.append(handle)
        return handle

    indexer = IndexerProcess(
        launcher=launch,
        state=lambda: DaemonState.RUNNING if launched else DaemonState.STOPPED,
        stop=lambda: stops.append(True),
        sleep=lambda _seconds: None,
        clock=_ticking_clock(),
    )
    shell = ShellViewModel(status=status, indexer=indexer, runner=run_now)

    state = shell.refresh()
    assert status_line(state.status, state.daemon, catalog).paused is False

    shell.pause_ocr()
    line = status_line(shell.state.status, shell.state.daemon, catalog)
    assert line.paused is True
    assert line.can_pause is True

    shell.resume_ocr()
    assert status.calls == ["pause", "resume"]
    assert status_line(shell.state.status, shell.state.daemon, catalog).paused is False

    shell.update_now()
    assert len(launched) == 1, "update now starts a stopped indexer"
    shell.stop_indexer()
    assert stops == [True]


# --- overview, status and activity (real index) -------------------------------------------
