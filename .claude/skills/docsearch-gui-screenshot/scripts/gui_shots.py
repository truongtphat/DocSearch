"""Screenshots of every GUI tab and dialog, on a synthetic index (M8-T08).

Needs the project venv (it imports ``docsearch`` and ``docsearch_testkit``)::

    .venv\\Scripts\\python .claude/skills/docsearch-gui-screenshot/scripts/gui_shots.py ^
        --out reports/screens

Steps: a temp folder receives a fictional corpus (text PDFs, one scanned PDF, DOCX, XLSX and one
corrupt file), one indexing pass runs in-process, then the desktop window is built the way the
app builds it. Every tab, the settings dialog and the first-run wizard are grabbed to PNG files.
Widgets are never shown on screen (``WA_DontShowOnScreen``) but use the Windows platform so
that fonts render. Exit codes: 0 all files written, 1 a grab was blank or the run failed, 2 bad
arguments. Output lines are ``OK <file> <w>x<h>`` or ``BLANK <file>``; no document text or
paths are printed.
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
from pathlib import Path

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication, QWidget

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import ENV_DATA_DIR
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import FileState, RunKind
from docsearch.gui.app import _make_window
from docsearch.gui.container import (
    GuiContainer,
    build_gui_container,
    build_indexer,
    build_settings_view_model,
)
from docsearch.gui.theme import apply_theme
from docsearch.gui.viewmodels.wizard_vm import WizardViewModel
from docsearch.gui.views.main_window import TAB_ACTIVITY, TAB_OVERVIEW, TAB_SEARCH, MainWindow
from docsearch.gui.views.settings import SettingsDialog
from docsearch.gui.views.wizard import FirstRunWizard
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.services.indexing import IndexingService, open_default_index
from docsearch_testkit.docx_gen import generate_docx_set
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
TAB_IDS = (TAB_OVERVIEW, TAB_SEARCH, TAB_ACTIVITY)
DIALOG_IDS = ("settings", "wizard")
WORK_PREFIX = "work-"
DOCUMENT_SUFFIXES = frozenset({".pdf", ".docx", ".xlsx"})
TEXT_PDF_COUNT = 9
DOCX_COUNT = 3
CORPUS_SEED = 4242
SCAN_SEED = 77
SCAN_PROFILE = "clean_300"
CORRUPT_NAME = "corrupt_sample.pdf"
CORRUPT_BYTES = b"This plain text file only has a .pdf name, so it cannot be read.\n"
SETTLE_MS = 10_000
TIMER_WAIT_S = 2.0  # longer than the shell status poll (1 s), so the first poll has run
TICK_S = 0.05
MIN_WORD_CHARS = 4
REMOVE_ATTEMPTS = 10
REMOVE_PAUSE_S = 0.3
EXIT_OK = 0
EXIT_FAIL = 1
EXIT_USAGE = 2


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


def _sample_word(pdf: Path) -> str:
    """A word of at least four letters from the synthetic text of ``pdf`` (never printed)."""
    for unit in read_truth(pdf).units:
        for token in unit.text.split():
            if token.isalpha() and len(token) >= MIN_WORD_CHARS:
                return token
    raise DocSearchError("the synthetic corpus has no searchable word")


def build_corpus(work: Path, docs: Path) -> str:
    """Generate the fictional corpus under ``docs``; return a word to search for."""
    text_dir = work / "text"
    text_pdfs = generate_set_a(text_dir, count=TEXT_PDF_COUNT, seed=CORPUS_SEED)
    scan_src = work / "scan_src"
    generate_set_a(scan_src, count=1, seed=SCAN_SEED)
    scan_out = work / "scans"
    generate_scans(scan_src, scan_out, [SCAN_PROFILE], seed=SCAN_SEED)
    generate_docx_set(work / "word", count=DOCX_COUNT, seed=CORPUS_SEED)
    generate_xlsx_set(work / "excel", seed=CORPUS_SEED)
    for group, source in (
        ("text", text_dir),
        ("scanned", scan_out),
        ("word", work / "word"),
        ("excel", work / "excel"),
    ):
        _copy_group(source, docs, group)
    (docs / CORRUPT_NAME).write_bytes(CORRUPT_BYTES)
    return _sample_word(text_pdfs[0])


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


def run_shots(out: Path, lang: str, size: tuple[int, int], work: Path) -> int:
    """Build the corpus, index it, and write every screenshot. Returns the exit code."""
    os.environ[ENV_DATA_DIR] = str(work / "data")
    os.environ[ENV_QT_PLATFORM] = RENDER_PLATFORM
    _quiet_library_logs()
    docs = work / "docs"
    word = build_corpus(work, docs)
    settings = Settings(roots=(docs,), ui_language=lang)
    config_file = work / "config.toml"
    write_settings(settings, config_file)
    IndexingService(settings).run(RunKind.MANUAL)
    queue_scanned_pages()
    app = QApplication.instance()
    if not isinstance(app, QApplication):
        app = QApplication(sys.argv[:1])
    apply_theme(app)
    gui = build_gui_container(settings, config_file=config_file, indexer=build_indexer())
    gui.catalog.set_language(lang)
    window = _make_window(gui, on_problems_opened=_nothing)
    _prepare(window, size)
    window.show()
    gui.search.set_query(word)
    gui.search.run()
    settle(app)
    results = [_capture_tab(app, window, out, lang, tab) for tab in TAB_IDS]
    results.append(_capture_settings(app, gui, out, lang))
    results.append(_capture_wizard(app, gui, settings, out, lang))
    window.close()
    app.processEvents()
    return EXIT_OK if all(results) else EXIT_FAIL


def _nothing() -> None:
    """The problems hook of the screenshot window: there is no tray."""


def _capture_tab(app: QApplication, window: MainWindow, out: Path, lang: str, tab: str) -> bool:
    """Show one tab of the main window and grab it as ``<lang>-<tab>.png``."""
    window.show_tab(tab)
    app.processEvents()
    return _save_grab(app, window, out, f"{lang}-{tab}.png")


def _capture_settings(app: QApplication, gui: GuiContainer, out: Path, lang: str) -> bool:
    """Open the settings dialog without modality, grab it as ``<lang>-settings.png``, close it."""
    dialog = SettingsDialog(build_settings_view_model(gui), gui.catalog)
    _prepare(dialog)
    dialog.show()
    ok = _save_grab(app, dialog, out, f"{lang}-settings.png")
    dialog.close()
    app.processEvents()
    return ok


def _capture_wizard(
    app: QApplication, gui: GuiContainer, settings: Settings, out: Path, lang: str
) -> bool:
    """Show the first-run wizard, grab it as ``<lang>-wizard.png``, close it."""
    vm = WizardViewModel(base=settings, save=gui.save, indexer=gui.indexer)
    wizard = FirstRunWizard(vm, gui.catalog)
    _prepare(wizard)
    wizard.show()
    ok = _save_grab(app, wizard, out, f"{lang}-wizard.png")
    wizard.close()
    app.processEvents()
    return ok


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
        return run_shots(out, args.lang, args.size, work)
    except DocSearchError as exc:
        sys.stderr.write(f"screenshot run failed: {exc}\n")
        return EXIT_FAIL
    finally:
        if not args.keep and not remove_work(work):
            sys.stderr.write(f"warning: could not remove the work folder {work.name}\n")


if __name__ == "__main__":
    sys.exit(main())
