"""Screenshots of every GUI tab and dialog, on a synthetic index (M8-T08, M8-T10).

Needs the project venv (it imports ``docsearch`` and ``docsearch_testkit``)::

    .venv\\Scripts\\python .claude/skills/docsearch-gui-screenshot/scripts/gui_shots.py ^
        --out reports/screens

Steps: a temp folder receives a fictional corpus (text PDFs, one scanned PDF, DOCX, XLSX and one
corrupt file), one indexing pass runs in-process, then the desktop window is built the way the
app builds it. Every tab, each section of the Settings tab, the first-run wizard and the
preview of a PDF and of a Word result are grabbed to PNG files. The results are selected
through the result list itself, so the preview loads the way it does for a user.
Widgets are never shown on screen (``WA_DontShowOnScreen``) but use the Windows platform so
that fonts render. ``--dark`` sets the ``theme`` setting to ``dark`` (the app's dark tokens,
M14-T03) and forces the Qt dark colour scheme for native parts; every file name gets ``-dark``.
Exit codes: 0 all files written, 1 a grab was blank or the run failed, 2 bad arguments. Output
lines are ``OK <file> <w>x<h>``, ``BLANK <file>`` or a failure line; no document text or paths are
printed.
"""

from __future__ import annotations

import argparse
import logging
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QWidget

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.common.paths import ENV_DATA_DIR, LOGS_DIR_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.domain.enums import FileState, RunKind
from docsearch.gui.app import _make_window
from docsearch.gui.container import (
    GuiContainer,
    build_archives_view_model,
    build_gui_container,
    build_indexer,
    config_loader,
    config_saver,
)
from docsearch.gui.standard_folders import DESKTOP_NAME_KEY, DOCUMENTS_NAME_KEY
from docsearch.gui.theme import ThemeController, apply_theme
from docsearch.gui.viewmodels.agents_vm import AgentWarning
from docsearch.gui.viewmodels.preview_vm import PreviewViewModel
from docsearch.gui.viewmodels.wizard_vm import SuggestedFolder, WizardViewModel
from docsearch.gui.views.agent_connect_dialog import AgentConnectDialog
from docsearch.gui.views.agent_warning_dialog import AgentWarningDialog
from docsearch.gui.views.archives_dialog import ArchivesDialog
from docsearch.gui.views.history_card import HistoryCard
from docsearch.gui.views.invoice_table import FLAGS_COLUMN, InvoiceTableView
from docsearch.gui.views.invoices_page import InvoicesPage
from docsearch.gui.views.main_window import (
    TAB_INVOICES,
    TAB_OVERVIEW,
    TAB_SEARCH,
    MainWindow,
)
from docsearch.gui.views.overview_page import OverviewPage
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.gui.widgets.result_list import ResultListModel
from docsearch.gui.widgets.result_list_view import ResultListView
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.platform.app_mode import windows_app_mode
from docsearch.search.query import MatchType
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.indexing import IndexingService, open_default_index
from docsearch_testkit.archives import write_zip
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.einvoice_gen import generate_einvoices
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import read_truth
from docsearch_testkit.xlsx_gen import generate_xlsx_set

ENV_QT_PLATFORM = "QT_QPA_PLATFORM"
RENDER_PLATFORM = "windows"  # the offscreen platform has no fonts, so grabs would be empty
REPO = Path(__file__).resolve().parents[4]
DEFAULT_OUT = REPO / "reports" / "screens"
DEFAULT_SIZE = (1366, 768)
LANGUAGES = ("vi", "en")
TAB_IDS = (TAB_OVERVIEW, TAB_SEARCH, TAB_INVOICES)
# The five sections of the Settings tab, one picture each in the main window (M14-T16).
SETTINGS_SECTIONS = ("general", "folders", "scans", "agents", "it")
SETTINGS_SCREENS = tuple(f"settings-{section}" for section in SETTINGS_SECTIONS)
WIZARD_SCREENS = ("wizard-language", "wizard-folders", "wizard-start")  # one per page (M14-T18)
DIALOG_IDS = (
    *WIZARD_SCREENS,
    "archives",
    "agent-warning",
    "agent-text-warning",
    "agent-connect",
)
PREVIEW_PDF = "search-preview-pdf"
PREVIEW_WORD = "search-preview-word"
ADVANCED_SCREEN = "search-advanced"  # the search tab with the Advanced panel open (M11-T14)
INVOICE_DETAIL_SCREEN = "invoices-detail"  # the first flagged invoice selected (M13-T11)
OVERVIEW_LOWER_SCREEN = "overview-lower"  # the Overview scrolled to its last cards (M14-T15)
LOG_WINDOW_SCREEN = (
    "log-window"  # the log window, from the Overview's history card, on a synthetic log (M13-T22)
)
LOG_PID = 4242  # the process of the synthetic log lines (M13-T22)
SCREENS = (
    *TAB_IDS,
    OVERVIEW_LOWER_SCREEN,
    LOG_WINDOW_SCREEN,
    INVOICE_DETAIL_SCREEN,
    *SETTINGS_SCREENS,
    *DIALOG_IDS,
    PREVIEW_PDF,
    PREVIEW_WORD,
    ADVANCED_SCREEN,
)
DARK_SUFFIX = "-dark"
PDF_SUFFIX = ".pdf"
DOCX_SUFFIX = ".docx"
WORK_PREFIX = "work-"
SAMPLE_ARCHIVE_FOLDER = "archives"
SAMPLE_ARCHIVE_NAME = "sample-archive.zip"
SAMPLE_ARCHIVE_TEXT = b"Fictional sample text for the archive screen.\n"
DOCUMENT_SUFFIXES = frozenset({PDF_SUFFIX, DOCX_SUFFIX, ".xlsx"})
TEXT_PDF_COUNT = 9
DOCX_COUNT = 3
CORPUS_SEED = 4242
EINVOICE_FOLDER = "einvoices"  # synthetic e-invoices, with a PDF twin for some (M13-T11)
EINVOICE_SEED = 13
SCAN_SEED = 77
SCAN_PROFILE = "clean_300"
CORRUPT_NAME = "corrupt_sample.pdf"
CORRUPT_BYTES = b"This plain text file only has a .pdf name, so it cannot be read.\n"
SETTLE_MS = 10_000
TIMER_WAIT_S = 2.0  # longer than the shell status poll (1 s), so the first poll has run
TICK_S = 0.05
ROW_WAIT_S = 30.0  # the first result page of a search is quick; this is a safety bound
PDF_PREVIEW_WAIT_S = 30.0
# Word may start for the first Word preview (original-layout PDF). A whole run takes about 30 s on
# the developer PC with Word installed, so 90 s is a wide bound.
WORD_PREVIEW_WAIT_S = 90.0
MIN_WORD_CHARS = 4
REMOVE_ATTEMPTS = 10
REMOVE_PAUSE_S = 0.3
# Two fictional agent apps seeded for the AI agents screens (M12-T06): one approved, one waiting.
SHOT_APP = "Example Agent"
SHOT_APP_VERSION = "1.2.0"
SHOT_PENDING_APP = "local-helper"
SHOT_PENDING_VERSION = "0.3"
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


@dataclass(frozen=True)
class SampleWords:
    """Words to search for: one from a text PDF, one from a DOCX (never printed)."""

    pdf: str
    docx: str


@dataclass(frozen=True)
class ShotSet:
    """Where the pictures go and how they are named (language and dark colour scheme)."""

    out: Path
    lang: str
    dark: bool

    def name(self, screen: str) -> str:
        """File name of one picture of this run."""
        return shot_name(self.lang, screen, dark=self.dark)


@dataclass(frozen=True)
class PreviewShot:
    """One preview picture: the query that finds a file of ``suffix`` and the wait allowed."""

    screen: str
    query: str
    suffix: str
    wait_s: float


def shot_name(lang: str, screen: str, *, dark: bool = False) -> str:
    """``<lang>-<screen>.png``; in dark mode the name gets ``-dark`` before the extension."""
    suffix = DARK_SUFFIX if dark else ""
    return f"{lang}-{screen}{suffix}.png"


def expected_names(lang: str, *, dark: bool = False) -> tuple[str, ...]:
    """Every file name one run writes, in the order the run writes them."""
    return tuple(shot_name(lang, screen, dark=dark) for screen in SCREENS)


def parse_size(text: str) -> tuple[int, int]:
    """Parse ``WIDTHxHEIGHT`` (for example ``1366x768``); anything else is an argparse error."""
    parts = text.lower().split("x")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise argparse.ArgumentTypeError(f"size must look like 1366x768, got {text!r}")
    width, height = int(parts[0]), int(parts[1])
    if not (200 <= width <= 7680 and 200 <= height <= 4320):
        raise argparse.ArgumentTypeError(f"size out of range: {text!r}")
    return width, height


def build_parser() -> argparse.ArgumentParser:
    """The command line of the screenshot tool."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder for PNGs")
    parser.add_argument("--lang", choices=LANGUAGES, default="vi", help="UI language")
    parser.add_argument(
        "--size", type=parse_size, default=DEFAULT_SIZE, help="window size, e.g. 1366x768"
    )
    parser.add_argument(
        "--dark",
        action="store_true",
        help="force the Qt dark colour scheme; file names get a -dark suffix",
    )
    parser.add_argument(
        "--keep", action="store_true", help="keep the temp folder with the synthetic data"
    )
    return parser


def is_blank(image: QImage) -> bool:
    """True when every pixel of ``image`` has the same colour (or the image is empty)."""
    if image.isNull() or image.width() == 0 or image.height() == 0:
        return True
    argb = image.convertToFormat(QImage.Format.Format_ARGB32)
    width, height = argb.width(), argb.height()
    row_bytes = width * 4
    per_line = argb.bytesPerLine()
    data = bytes(argb.constBits())
    first_row = data[:row_bytes]
    first_pixel = first_row[:4]
    if first_row != first_pixel * width:
        return False
    return all(data[y * per_line : y * per_line + row_bytes] == first_row for y in range(height))


def _copy_group(source: Path, docs: Path, group: str) -> None:
    """Copy the documents under ``source`` into ``docs/<group>``, keeping the layout."""
    for src in sorted(source.rglob("*")):
        if src.is_file() and src.suffix.lower() in DOCUMENT_SUFFIXES:
            dst = docs / group / src.relative_to(source)
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)


def _sample_word(doc: Path) -> str:
    """A word of at least four letters from the synthetic text of ``doc`` (never printed)."""
    for unit in read_truth(doc).units:
        for token in unit.text.split():
            if token.isalpha() and len(token) >= MIN_WORD_CHARS:
                return token
    raise DocSearchError("the synthetic corpus has no searchable word")


def build_corpus(work: Path, docs: Path) -> SampleWords:
    """Generate the fictional corpus under ``docs``; return words to search for."""
    text_dir = work / "text"
    text_pdfs = generate_set_a(text_dir, count=TEXT_PDF_COUNT, seed=CORPUS_SEED)
    scan_src = work / "scan_src"
    generate_set_a(scan_src, count=1, seed=SCAN_SEED)
    scan_out = work / "scans"
    generate_scans(scan_src, scan_out, [SCAN_PROFILE], seed=SCAN_SEED)
    word_dir = work / "word"
    word_docs = generate_docx_set(word_dir, count=DOCX_COUNT, seed=CORPUS_SEED)
    generate_xlsx_set(work / "excel", seed=CORPUS_SEED)
    generate_einvoices(docs / EINVOICE_FOLDER, seed=EINVOICE_SEED)
    for group, source in (
        ("text", text_dir),
        ("scanned", scan_out),
        ("word", word_dir),
        ("excel", work / "excel"),
    ):
        _copy_group(source, docs, group)
    (docs / CORRUPT_NAME).write_bytes(CORRUPT_BYTES)
    return SampleWords(pdf=_sample_word(text_pdfs[0]), docx=_sample_word(word_docs[0]))


def queue_scanned_pages() -> int:
    """Queue every page of the scanned files for OCR, without running OCR (the tile needs it).

    The indexing pass only marks scanned files ``ocr_pending``; the OCR pass is what queues their
    pages. Here the queue is filled directly, so the "waiting for OCR" tile is non-zero. No page
    is read or changed. Returns the number of files queued.
    """
    conn = open_default_index()
    try:
        queue = OcrJobQueue(conn, SystemClock())
        records = list(FileRepository(conn).iter_by_state(FileState.OCR_PENDING))
        for record in records:
            if record.id is None:
                raise DocSearchError("an indexed file has no database id")
            pages = max(record.page_count or 1, 1)
            queue.enqueue(record.id, range(1, pages + 1), priority=pages)
        return len(records)
    finally:
        conn.close()


def settle(app: QApplication) -> None:
    """Let the thread pool finish, then pump events for the window's timers (status poll)."""
    QThreadPool.globalInstance().waitForDone(SETTLE_MS)
    deadline = time.monotonic() + TIMER_WAIT_S
    while time.monotonic() < deadline:
        app.processEvents()
        time.sleep(TICK_S)
    app.processEvents()


def _prepare(widget: QWidget, size: tuple[int, int] | None = None) -> None:
    """Keep the widget off the screen; give it a size when one is wanted."""
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    if size is not None:
        widget.resize(*size)


def _save_grab(app: QApplication, widget: QWidget, out: Path, name: str) -> bool:
    """Grab ``widget`` to ``out/name``; print ``OK`` or ``BLANK``. True when it is not blank."""
    settle(app)
    image = widget.grab().toImage()
    if is_blank(image):
        print(f"BLANK {name}")
        return False
    # Qt picks the PNG format from the file suffix.
    if not image.save(str(out / name)):
        print(f"SAVE-FAILED {name}")
        return False
    print(f"OK {name} {image.width()}x{image.height()}")
    return True


def _quiet_library_logs() -> None:
    """Stop the ``docsearch`` log lines: they carry temp paths, and the corrupt file is expected.

    The indexer warns about the corrupt sample file on every run; the warning would print a path
    inside the temp folder, which this tool never shows. The failure itself is still in the index.
    """
    logging.getLogger("docsearch").setLevel(logging.CRITICAL)


def _application(dark: bool) -> QApplication:
    """The one Qt application; in dark mode the colour scheme is forced before any widget."""
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(sys.argv[:1])
    if dark:
        app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
    return app


def run_shots(out: Path, lang: str, size: tuple[int, int], work: Path, dark: bool) -> int:
    """Build the corpus, index it, and write every screenshot. Returns the exit code."""
    os.environ[ENV_DATA_DIR] = str(work / "data")
    os.environ[ENV_QT_PLATFORM] = RENDER_PLATFORM
    _quiet_library_logs()
    docs = work / "docs"
    words = build_corpus(work, docs)
    theme = "dark" if dark else "light"
    settings = Settings(roots=(docs,), ui_language=lang, theme=theme)
    config_file = work / "config.toml"
    write_settings(settings, config_file)
    IndexingService(settings).run(RunKind.MANUAL)
    queue_scanned_pages()
    write_sample_archive(docs)
    write_log_fixture(work / "data" / LOGS_DIR_NAME, date.today())
    seed_agent_apps(config_file)
    app = _application(dark)
    apply_theme(app)
    ThemeController(app, None, settings.theme, windows_app_mode)
    gui = build_gui_container(settings, config_file=config_file, indexer=build_indexer())
    gui.catalog.set_language(lang)
    window = _make_window(gui, on_problems_opened=_nothing)
    _prepare(window, size)
    window.show()
    shots = ShotSet(out=out, lang=lang, dark=dark)
    gui.search.set_query(words.pdf)
    gui.search.run()
    settle(app)
    results = [_capture_tab(app, window, shots, tab) for tab in TAB_IDS]
    results.append(_capture_invoice_detail(app, window, shots))
    results.append(_capture_overview_lower(app, window, shots))
    results.append(_capture_log_window(app, window, shots))
    results.extend(_capture_settings_sections(app, window, gui, shots))
    results.extend(_capture_wizard(app, gui, settings, shots, work))
    results.append(_capture_archives(app, gui, shots))
    results.append(_capture_agent_dialog(app, gui, shots, AgentWarning.CLOUD, "agent-warning"))
    results.append(_capture_agent_dialog(app, gui, shots, AgentWarning.TEXT, "agent-text-warning"))
    results.append(_capture_agent_connect(app, gui, shots))
    previews = (
        PreviewShot(PREVIEW_PDF, words.pdf, PDF_SUFFIX, PDF_PREVIEW_WAIT_S),
        PreviewShot(PREVIEW_WORD, words.docx, DOCX_SUFFIX, WORD_PREVIEW_WAIT_S),
    )
    results.extend(_capture_preview(app, window, gui, shots, case) for case in previews)
    results.append(_capture_advanced(app, window, gui, shots, words.pdf))
    window.close()
    app.processEvents()
    return EXIT_OK if all(results) else EXIT_FAIL


def _nothing() -> None:
    """The problems hook of the screenshot window: there is no tray."""


def _capture_tab(app: QApplication, window: MainWindow, shots: ShotSet, tab: str) -> bool:
    """Show one tab of the main window and grab it as ``<lang>-<tab>.png``."""
    window.show_tab(tab)
    app.processEvents()
    return _save_grab(app, window, shots.out, shots.name(tab))


def _capture_invoice_detail(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The Invoices tab with its first flagged invoice selected, as ``<lang>-invoices-detail.png``.

    The row is chosen from the list's own model (its flag column shows the badge); the selection
    goes through the view, so the detail loads the way it does for a user.
    """
    name = shots.name(INVOICE_DETAIL_SCREEN)
    window.show_tab(TAB_INVOICES)
    settle(app)
    page = window.findChild(InvoicesPage)
    if page is None:
        raise DocSearchError("the window has no invoices page")
    view = page.findChild(InvoiceTableView)
    if view is None:
        raise DocSearchError("the invoices page has no list")
    model = view.model()
    for row in range(model.rowCount()):
        if model.data(model.index(row, FLAGS_COLUMN)):
            view.selectRow(row)
            return _save_grab(app, window, shots.out, name)
    print(f"NO-RESULT {name}")
    return False


def _capture_overview_lower(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The Overview scrolled to its last cards: ``<lang>-overview-lower.png`` (M14-T15)."""
    window.show_tab(TAB_OVERVIEW)
    page = window.findChild(OverviewPage)
    if page is None:
        raise DocSearchError("the window has no overview page")
    page.scroll_to_end()
    return _save_grab(app, window, shots.out, shots.name(OVERVIEW_LOWER_SCREEN))


def _capture_log_window(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
    """The log window, opened from the Overview's history card: ``<lang>-log-window.png``."""
    window.show_tab(TAB_OVERVIEW)
    card = window.findChild(HistoryCard)
    if card is None:
        raise DocSearchError("the overview has no history card")
    card.open_log()
    log_window = card.log_window()
    if log_window is None:
        raise DocSearchError("the history card did not open the log window")
    saved = _save_grab(app, log_window, shots.out, shots.name(LOG_WINDOW_SCREEN))
    log_window.close()
    return saved


def _capture_settings_sections(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet
) -> list[bool]:
    """The Settings tab opened on each section, grabbed as ``<lang>-settings-<section>.png``.

    The AI agents section lists the fictional agent apps, so the agents are read first. The
    Search tab is shown again at the end, as the later captures expect.
    """
    results: list[bool] = []
    for section in SETTINGS_SECTIONS:
        if section == "agents":
            gui.agents.refresh()
        window.open_settings(section)
        app.processEvents()
        results.append(_save_grab(app, window, shots.out, shots.name(f"settings-{section}")))
    window.show_tab(TAB_SEARCH)
    app.processEvents()
    return results


def seed_agent_apps(config_file: Path) -> None:
    """Switch AI agent access on and record two fictional agent apps (M12-T06).

    One is approved for file details; the other waits for approval, so the top-bar badge shows.
    The service writes the config file and the index, both in the temp folder of this run.
    """
    service = AgentAccessService(load=config_loader(config_file), save=config_saver(config_file))
    service.enable(WARNING_VERSION)
    service.seen(SHOT_APP, SHOT_APP_VERSION)
    service.approve(SHOT_APP, allow_text=False, accepted_version=WARNING_VERSION)
    service.seen(SHOT_PENDING_APP, SHOT_PENDING_VERSION)
    # A few fictional tool calls for the "Recent activity" table (M14-T17): allowed and blocked.
    service.record_call(SHOT_APP, "search_documents", True)
    service.record_call(SHOT_APP, "index_status", True)
    service.record_call(SHOT_APP, "read_page", False)
    service.record_call(SHOT_PENDING_APP, "search_documents", False)


def _capture_agent_dialog(
    app: QApplication, gui: GuiContainer, shots: ShotSet, warning: AgentWarning, screen: str
) -> bool:
    """One AI agent warning with its tick box empty, grabbed as ``<lang>-<screen>.png``."""
    dialog = AgentWarningDialog(warning, gui.catalog)
    _prepare(dialog)
    dialog.show()
    ok = _save_grab(app, dialog, shots.out, shots.name(screen))
    dialog.close()
    app.processEvents()
    return ok


def _capture_agent_connect(app: QApplication, gui: GuiContainer, shots: ShotSet) -> bool:
    """The "How to connect" dialog, grabbed as ``<lang>-agent-connect.png``."""
    dialog = AgentConnectDialog(gui.agents.connect_snippets(), gui.catalog)
    _prepare(dialog)
    dialog.show()
    ok = _save_grab(app, dialog, shots.out, shots.name("agent-connect"))
    dialog.close()
    app.processEvents()
    return ok


def _capture_wizard(
    app: QApplication, gui: GuiContainer, settings: Settings, shots: ShotSet, work: Path
) -> list[bool]:
    """Show the first-run wizard on each of its pages, grab each as ``<lang>-wizard-<page>.png``.

    The Documents and Desktop boxes point at fictional folders made in the work folder, never at
    the user's own folders.
    """
    suggested = (
        SuggestedFolder(DOCUMENTS_NAME_KEY, _fictional_folder(work, "Documents")),
        SuggestedFolder(DESKTOP_NAME_KEY, _fictional_folder(work, "Desktop")),
    )
    vm = WizardViewModel(
        base=settings,
        save=gui.save,
        indexer=gui.indexer,
        catalog=gui.catalog,
        suggested=suggested,
    )
    wizard = FirstRunWizard(vm, gui.catalog)
    _prepare(wizard)
    wizard.show()
    results: list[bool] = []
    for page_id, screen in zip(wizard.pageIds(), WIZARD_SCREENS, strict=True):
        wizard.setCurrentId(page_id)
        results.append(_save_grab(app, wizard, shots.out, shots.name(screen)))
    wizard.close()
    app.processEvents()
    return results


def _fictional_folder(work: Path, name: str) -> Path:
    """An empty folder of the work folder that stands for one of the user's folders."""
    folder = work / "wizard" / name
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def log_fixture_lines(day: date) -> tuple[str, ...]:
    """Synthetic log lines of one day: start-up, INFO, WARNING, an ERROR with a traceback.

    The names are fictional; the lines are in the format the app's daily log file uses.
    """

    def stamp(minute: int) -> str:
        return f"{day.isoformat()} 09:{minute:02d}:00,000 [{LOG_PID}]"

    return (
        f"{stamp(0)} INFO docsearch.start: desktop app started: DocSearch 1.0.0, Python 3.12, "
        "fictional platform, packaged=False",
        f"{stamp(1)} INFO docsearch.indexer: Indexed folder Sample folder A",
        f"{stamp(2)} WARNING docsearch.extract: Tệp mẫu chưa có lớp chữ, cần OCR: Hồ sơ mẫu 01.pdf",
        f"{stamp(3)} INFO docsearch.search: Search finished in 0.12 s",
        f"{stamp(4)} ERROR docsearch.extract: Could not read the file: Biên bản mẫu 02.docx",
        "Traceback (most recent call last):",
        '  File "fictional/extract.py", line 42, in read',
        "docsearch.common.errors.CorruptFileError: the file is damaged",
        f"{stamp(5)} WARNING docsearch.invoices: Hóa đơn mẫu có tổng tiền không khớp với các dòng",
    )


def write_log_fixture(log_dir: Path, day: date) -> Path:
    """Write the synthetic log of ``day`` into the run's log folder; the Log tab reads it."""
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / log_file_name(day)
    path.write_text("\n".join(log_fixture_lines(day)) + "\n", encoding="utf-8")
    return path


def write_sample_archive(docs: Path) -> Path:
    """Put one fictional ZIP next to the corpus, so the Extract archives dialog has a plan.

    Written after indexing: the archive is only planned, never extracted, by the screenshot run.
    """
    folder = docs / SAMPLE_ARCHIVE_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    return write_zip(folder / SAMPLE_ARCHIVE_NAME, {"readme.txt": SAMPLE_ARCHIVE_TEXT})


def _capture_archives(app: QApplication, gui: GuiContainer, shots: ShotSet) -> bool:
    """Open the Extract archives dialog, wait for the plan, grab it as ``<lang>-archives.png``.

    The dialog stays on its READY page: nothing is extracted.
    """
    dialog = ArchivesDialog(build_archives_view_model(gui), gui.catalog)
    _prepare(dialog)
    dialog.show()
    settle(app)
    ok = _save_grab(app, dialog, shots.out, shots.name("archives"))
    dialog.close()
    app.processEvents()
    return ok


def _capture_preview(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet, case: PreviewShot
) -> bool:
    """Search, select the first result of the wanted kind, wait for its preview, grab the window.

    The selection is the list's own current row, which is what a click or the arrow keys set;
    the preview view model then loads the unit as it does for a user.
    """
    name = shots.name(case.screen)
    gui.search.set_query(case.query)
    gui.search.run()
    settle(app)
    window.show_tab(TAB_SEARCH)
    view = _result_view(window)
    row = _wait_for_row(app, view, case.suffix, ROW_WAIT_S)
    if row is None:
        print(f"NO-RESULT {name}")
        return False
    view.setCurrentIndex(_result_model(view).index(row, 0))
    reason = _wait_for_preview(app, gui.preview, case.wait_s)
    if reason is not None:
        print(f"PREVIEW-FAILED {name} {reason}")
        return False
    return _save_grab(app, window, shots.out, name)


def _capture_advanced(
    app: QApplication, window: MainWindow, gui: GuiContainer, shots: ShotSet, query: str
) -> bool:
    """The search tab with the Advanced panel open and one option set ("any word"), so the badge
    and the "Filtered: ..." line show; grabbed as ``<lang>-search-advanced.png`` (M11-T14)."""
    gui.search.set_query(query)
    gui.search.set_match(MatchType.ANY)
    gui.search.run()
    settle(app)
    window.show_tab(TAB_SEARCH)
    window.search_page.filters.set_advanced_open(True)
    app.processEvents()
    return _save_grab(app, window, shots.out, shots.name(ADVANCED_SCREEN))


def _result_view(window: MainWindow) -> ResultListView:
    """The result list of the search page of ``window``."""
    view = window.search_page.findChild(ResultListView)
    if view is None:
        raise DocSearchError("the search page has no result list")
    return view


def _result_model(view: ResultListView) -> ResultListModel:
    """The model behind the result list (the view's own model, not a copy)."""
    model = view.model()
    if not isinstance(model, ResultListModel):
        raise DocSearchError("the result list has no result model")
    return model


def _wait_for_row(
    app: QApplication, view: ResultListView, suffix: str, timeout_s: float
) -> int | None:
    """Row of the first result whose file ends with ``suffix``, or None.

    Rows are read in order; a row whose page is still loading stops the scan, the events are
    pumped and the scan starts again, until the bound. Returns None when no such row exists.
    """
    model = _result_model(view)
    deadline = time.monotonic() + timeout_s
    while True:
        pending = False
        for row in range(model.rowCount()):
            hit = model.hit_at(row)
            if hit is None:
                pending = True
                break
            if hit.file_path.suffix.lower() == suffix:
                return row
        if not pending or time.monotonic() >= deadline:
            return None
        app.processEvents()
        time.sleep(TICK_S)


def _wait_for_preview(app: QApplication, preview: PreviewViewModel, timeout_s: float) -> str | None:
    """Pump events until the preview is no longer busy or preparing.

    Returns None when a unit is shown, else the reason (``timeout after N s`` or the catalog key
    of the error). The text is never a document text.
    """
    deadline = time.monotonic() + timeout_s
    while preview.busy or preview.preparing:
        if time.monotonic() >= deadline:
            return f"timeout after {timeout_s:g} s"
        app.processEvents()
        time.sleep(TICK_S)
    app.processEvents()
    if preview.current is None:
        return preview.error or "no preview"
    return None


def remove_work(
    work: Path, attempts: int = REMOVE_ATTEMPTS, pause_s: float = REMOVE_PAUSE_S
) -> bool:
    """Delete the work folder, retrying while Windows still holds a file in it (a closing
    database, a virus scan). Returns False when it is still there after the last attempt."""
    for attempt in range(attempts):
        shutil.rmtree(work, ignore_errors=True)
        if not work.exists():
            return True
        if attempt + 1 < attempts:
            time.sleep(pause_s)
    return False


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool; returns the process exit code."""
    args = build_parser().parse_args(argv)
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    # The work folder sits inside the output folder: result rows show full paths, and this keeps
    # the user's profile folder out of the pictures.
    work = Path(tempfile.mkdtemp(prefix=WORK_PREFIX, dir=out))
    try:
        return run_shots(out, args.lang, args.size, work, args.dark)
    except DocSearchError as exc:
        sys.stderr.write(f"screenshot run failed: {exc}\n")
        return EXIT_FAIL
    finally:
        if not args.keep and not remove_work(work):
            sys.stderr.write(f"warning: could not remove the work folder {work.name}\n")


if __name__ == "__main__":
    sys.exit(main())
