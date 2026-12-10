"""The window never freezes: the longest UI event-loop stall stays under 100 ms (M5-T11).

Scenario A (marker ``gui``, always runs): the main window with fake services. The status
snapshot takes 30 ms and each search takes 80 ms, both in the service call. Twenty searches are
typed (Enter pressed), a result is selected each time so the preview opens, and the status poll
ticks once a second. The stall probe must stay under the limit, which shows that the slow calls
run off the UI thread.

Scenario B (markers ``gui``, ``ocr``, ``slow``): the real indexer daemon (``docsearch index
--daemon``) OCRs a folder of fake scans in a temporary app-data folder while the real GUI
container polls the status. The probe covers the whole run, until the OCR queue is empty. The
scenario skips when Tesseract or its language data is missing.

Each scenario runs again once when its first attempt is at or over the limit. The attempts and
the largest stall are printed (run with ``-s``) and written to ``reports/gui_stall.txt``, which
holds aggregate numbers only.
"""

from __future__ import annotations

import io
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import NoReturn

import pytest
from PIL import Image
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from docsearch.common.paths import ENV_DATA_DIR
from docsearch.config.loader import load_settings, write_settings
from docsearch.config.settings import Settings
from docsearch.domain.search_spec import Period, SortOrder
from docsearch.domain.status import StatusReport
from docsearch.gui.container import build_gui_container
from docsearch.gui.indexer_process import IndexerProcess
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.result_model import PAGE_SIZE
from docsearch.gui.viewmodels.search_vm import SearchViewModel
from docsearch.gui.viewmodels.shell_vm import ShellState, ShellViewModel
from docsearch.gui.views.main_window import MainWindow
from docsearch.gui.workers import PoolRunner
from docsearch.ocr.base import OcrSettings
from docsearch.ocr.tesseract_engine import tessdata_folder
from docsearch.search.query import FilterSpec, MatchType, SearchMode
from docsearch.services.daemon import DaemonState
from docsearch.services.preview import PagePreview
from docsearch.services.search import SearchResult
from docsearch.services.status import StatusService
from docsearch.text.languages import builtin_packs
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from tests.gui.search_fakes import FakeSearchService, english_catalog
from tests.gui.stall_probe import StallProbe
from tests.integration.ocr_support import skip_without_tesseract

pytestmark = pytest.mark.gui

ENV_CONFIG = "DOCSEARCH_CONFIG"
STALL_LIMIT_MS = 100.0
ATTEMPTS = 2  # one run, and one retry when the first run is at or over the limit
WARM_UP_SECONDS = 1.0  # first show and layout; gaps before this are not counted
SNAPSHOT_SECONDS = 0.030
SEARCH_SECONDS = 0.080
SEARCHES = 20
PREVIEW_PIXELS = (200, 260)
SCAN_DOCUMENTS = 20
MIN_SCAN_PAGES = 20
# Window for the whole OCR run of scenario B (the criterion is the stall, not the speed).
# Measured full runs of the 76 scanned pages: M5 gate ~57 s; M6 gate 41-43 pages per 60 s;
# M8 gate 70 of 76 pages per 60 s. 150 s is about twice the slowest full run seen.
OCR_SECONDS = 150.0
WAIT_STEP_MS = 50
SEARCH_TIMEOUT_MS = 5000
REPORT = Path(__file__).resolve().parents[2] / "reports" / "gui_stall.txt"


class SlowStatus(StatusService):
    """The status service with a 30 ms snapshot, as a slow index read would be."""

    def __init__(self) -> None:
        super().__init__(exists=lambda: True)

    def snapshot(self) -> StatusReport:
        time.sleep(SNAPSHOT_SECONDS)
        return StatusReport(indexed=True)


class SlowSearch(FakeSearchService):
    """A search service where each page takes 80 ms."""

    def search(
        self,
        text: str,
        *,
        mode: SearchMode = SearchMode.NORMAL,
        filters: FilterSpec | None = None,
        page: int = 1,
        page_size: int = PAGE_SIZE,
        match: MatchType = MatchType.ALL,
        sort: SortOrder = SortOrder.RELEVANCE,
        period: Period | None = None,
    ) -> SearchResult:
        time.sleep(SEARCH_SECONDS)
        return super().search(text, mode=mode, filters=filters, page=page, page_size=page_size)


class FastPreview:
    """A preview service that answers at once with one page image."""

    def __init__(self) -> None:
        buffer = io.BytesIO()
        Image.new("RGB", PREVIEW_PIXELS, "white").save(buffer, format="PNG")
        self._png = buffer.getvalue()

    def preview(
        self, file_path: Path, unit_number: int, words: Sequence[str], *, width_px: int = 900
    ) -> PagePreview:
        return PagePreview(
            image_png=self._png,
            text=None,
            highlights=(),
            match_count=0,
            unit_count=1,
        )

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        return (1,)

    def needs_layout(self, file_path: Path) -> bool:
        return False


def _no_launch(args: Sequence[str]) -> NoReturn:
    raise AssertionError(f"scenario A must not start the indexer: {tuple(args)!r}")


def _drive_searches(
    qtbot: QtBot, window: MainWindow, search: SearchViewModel, fake: SlowSearch
) -> None:
    """Type one query per search, wait for its result, then select a hit to open the preview."""
    for number in range(SEARCHES):
        window.search_page._edit.clear()
        qtbot.keyClicks(window.search_page._edit, f"hop dong {number}")
        qtbot.keyClick(window.search_page._edit, Qt.Key.Key_Return)
        qtbot.waitUntil(lambda n=number: len(fake.calls) > n, timeout=SEARCH_TIMEOUT_MS)
        qtbot.waitUntil(lambda: not search.busy and search.total > 0, timeout=SEARCH_TIMEOUT_MS)
        window.search_page._list.setCurrentIndex(window.search_page._list_model.index(0, 0))
        qtbot.wait(250)


def _scenario_a(qtbot: QtBot) -> float:
    """One run of scenario A. Returns the largest stall after the warm-up, in milliseconds."""
    catalog = english_catalog()
    status = SlowStatus()
    indexer = IndexerProcess(
        launcher=_no_launch, state=lambda: DaemonState.STOPPED, stop=lambda: None
    )
    shell = ShellViewModel(status=status, indexer=indexer, runner=PoolRunner())
    fake = SlowSearch()
    search = SearchViewModel(
        service=fake,
        status=status,
        index_exists=lambda: True,
        catalog=catalog,
        runner=PoolRunner(),
    )
    preview = PreviewViewModel(service=FastPreview(), runner=PoolRunner())
    window = MainWindow(search, shell, catalog, preview=preview)
    qtbot.addWidget(window)
    window.show()
    probe = StallProbe()
    probe.start()
    try:
        qtbot.wait(int(WARM_UP_SECONDS * 1000))
        _drive_searches(qtbot, window, search, fake)
        assert len(fake.calls) >= SEARCHES, "not every typed query reached the search service"
        assert preview.current is not None, "the preview did not open"
    finally:
        probe.stop()
    return probe.max_stall_ms(skip_first_seconds=WARM_UP_SECONDS)


def _scanned_folder(root: Path) -> Path:
    """Fake scans of generated set A documents; returns the folder the daemon indexes."""
    source = root / "source"
    generate_set_a(source, count=SCAN_DOCUMENTS, coverage=False)
    generate_scans(source, root / "scans", ["clean_300"])
    return root / "scans"


def _ocr_finished(state: ShellState) -> bool:
    ocr = state.status.ocr
    return ocr.total >= MIN_SCAN_PAGES and ocr.remaining == 0 and state.daemon is DaemonState.IDLE


def _wait_for_ocr(qtbot: QtBot, shell: ShellViewModel, deadline: float) -> None:
    """Let the event loop run (and the window poll) until the OCR queue is empty."""
    while not _ocr_finished(shell.state) and time.monotonic() < deadline:
        qtbot.wait(WAIT_STEP_MS)


def _installed_languages() -> tuple[str, ...]:
    """The shipped languages whose Tesseract data is in the language folder of this machine.

    Scenario B reads its scans with these languages only: a language without its data file
    fails every page (``ocr_failed``), which says nothing about responsiveness.
    """
    folder = tessdata_folder(OcrSettings())
    installed = tuple(
        pack.code
        for pack in builtin_packs()
        if (folder / f"{pack.tesseract_code}.traineddata").is_file()
    )
    return installed or tuple(pack.code for pack in builtin_packs())


def _scenario_b(qtbot: QtBot, root: Path, monkeypatch: pytest.MonkeyPatch) -> float:
    """One run of scenario B in its own folders. Returns the largest stall, in milliseconds."""
    scans = _scanned_folder(root)
    config_file = root / "config.toml"
    write_settings(Settings(roots=(scans,), languages=_installed_languages()), config_file)
    monkeypatch.setenv(ENV_DATA_DIR, str(root / "app-data"))
    monkeypatch.setenv(ENV_CONFIG, str(config_file))
    gui = build_gui_container(load_settings(config_file), config_file=config_file)
    window = MainWindow(
        gui.search,
        gui.shell,
        gui.catalog,
        preview=gui.preview,
        actions=gui.actions,
        saved=gui.saved,
        activity=gui.activity,
        problems=gui.problems,
        summary=gui.summary,
    )
    qtbot.addWidget(window)
    window.show()
    probe = StallProbe()
    probe.start()
    try:
        gui.shell.start_indexer()
        qtbot.wait(int(WARM_UP_SECONDS * 1000))
        started = time.monotonic()
        _wait_for_ocr(qtbot, gui.shell, started + OCR_SECONDS)
        ocr = gui.shell.state.status.ocr
        elapsed = time.monotonic() - started
        print(
            f"B OCR pages done {ocr.done} of {ocr.total} after {elapsed:.1f} s "
            f"({ocr.done / elapsed:.2f} pages/s, failed {ocr.failed})"
        )
        assert ocr.done > 0, "OCR did not progress"
        assert _ocr_finished(gui.shell.state), "OCR did not finish in time"
        print(f"B max stall including the warm-up second: {probe.max_stall_ms():.1f} ms")
    finally:
        probe.stop()
        stop_started = time.monotonic()
        gui.shell.stop_indexer()
        print(f"B stop request and daemon exit took {time.monotonic() - stop_started:.1f} s")
    assert not gui.indexer.is_running()
    return probe.max_stall_ms(skip_first_seconds=WARM_UP_SECONDS)


def _record(label: str, attempts: Sequence[float]) -> None:
    """Writes the attempts of one scenario to the report, replacing its earlier line."""
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    kept = REPORT.read_text(encoding="utf-8").splitlines() if REPORT.exists() else []
    kept = [line for line in kept if not line.startswith(f"{label}:")]
    values = ", ".join(f"{value:.1f}" for value in attempts)
    kept.append(f"{label}: max stall ms per attempt: {values} (limit {STALL_LIMIT_MS:.0f})")
    REPORT.write_text("\n".join(sorted(kept)) + "\n", encoding="utf-8")


def _measure(label: str, scenario: Callable[[int], float]) -> list[float]:
    """Runs the scenario, once more when the first attempt is at or over the limit."""
    attempts: list[float] = []
    for number in range(ATTEMPTS):
        stall = scenario(number)
        attempts.append(stall)
        print(f"{label} attempt {number + 1}: max stall {stall:.1f} ms")
        if stall < STALL_LIMIT_MS:
            break
    _record(label, attempts)
    return attempts


def test_scenario_a_slow_services_never_stall_the_window(qtbot: QtBot) -> None:
    attempts = _measure("A", lambda _number: _scenario_a(qtbot))

    assert attempts[-1] < STALL_LIMIT_MS, f"stall per attempt (ms): {attempts}"


@pytest.mark.ocr
@pytest.mark.slow
def test_scenario_b_real_ocr_run_never_stalls_the_window(
    qtbot: QtBot, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skip_without_tesseract()

    def run(number: int) -> float:
        return _scenario_b(qtbot, tmp_path / f"attempt-{number}", monkeypatch)

    attempts = _measure("B", run)

    assert attempts[-1] < STALL_LIMIT_MS, f"stall per attempt (ms): {attempts}"
