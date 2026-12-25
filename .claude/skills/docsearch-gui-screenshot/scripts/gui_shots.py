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
``--scale 125`` or ``150`` sets ``QT_SCALE_FACTOR`` before the application exists (M14-T20); the
file name gets ``-125`` or ``-150`` at its end. ``--size`` is in logical pixels. The fonts are the
bundled ones, loaded as the app loads them. The modules beside this one hold the constants
(``shot_base``), the corpus (``shot_corpus``), the grabs (``shot_capture``) and the dialogs
(``shot_dialogs``); ``shot_matrix`` runs this tool for every language, scale and theme.
Exit codes: 0 all files written, 1 a grab was blank or the run failed, 2 bad arguments. Output
lines are ``OK <file> <w>x<h>``, ``BLANK <file>`` or a failure line; no document text or paths are
printed.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
import time
from collections.abc import Sequence
from datetime import date
from pathlib import Path

from shot_app import _application, _nothing, _quiet_library_logs, apply_app_theme
from shot_base import (
    DEFAULT_OUT,
    DEFAULT_SCALE,
    DEFAULT_SIZE,
    DOCX_SUFFIX,
    ENV_QT_PLATFORM,
    ENV_QT_SCALE,
    EXIT_FAIL,
    EXIT_OK,
    LANGUAGES,
    PDF_PREVIEW_WAIT_S,
    PDF_SUFFIX,
    PREVIEW_PDF,
    PREVIEW_WORD,
    REMOVE_ATTEMPTS,
    REMOVE_PAUSE_S,
    RENDER_PLATFORM,
    ROW_WAIT_S,
    SCALES,
    TAB_IDS,
    WORD_PREVIEW_WAIT_S,
    WORK_PREFIX,
    PreviewShot,
    ShotSet,
    expected_names,
    scale_factor_text,
    shot_name,
)
from shot_capture import (
    _capture_advanced,
    _capture_history,
    _capture_invoice_detail,
    _capture_log_window,
    _capture_overview_lower,
    _capture_preview,
    _capture_tab,
    _prepare,
    _result_model,
    _result_view,
    _wait_for_preview,
    _wait_for_row,
    is_blank,
    settle,
)
from shot_contracts import (
    _capture_contract_correction,
    _capture_contract_detail,
    _capture_contract_word,
    _capture_contracts,
)
from shot_corpus import (
    build_contracts,
    build_corpus,
    log_fixture_lines,
    queue_scanned_pages,
    read_contract_fields,
    seed_agent_apps,
    write_log_fixture,
    write_sample_archive,
)
from shot_dialogs import (
    _capture_agent_connect,
    _capture_agent_dialog,
    _capture_archives,
    _capture_settings_sections,
    _capture_wizard,
)
from shot_invoices import _capture_invoice_pictures

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import ENV_DATA_DIR, LOGS_DIR_NAME
from docsearch.config.loader import write_settings
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.gui.app import _make_window
from docsearch.gui.container import build_gui_container, build_indexer
from docsearch.gui.viewmodels.agents_vm import AgentWarning
from docsearch.services.indexing import IndexingService

__all__ = [
    "DEFAULT_SIZE",
    "DOCX_SUFFIX",
    "ENV_QT_PLATFORM",
    "EXIT_FAIL",
    "EXIT_OK",
    "LANGUAGES",
    "PDF_PREVIEW_WAIT_S",
    "PDF_SUFFIX",
    "RENDER_PLATFORM",
    "ROW_WAIT_S",
    "WORD_PREVIEW_WAIT_S",
    "WORK_PREFIX",
    "PreviewShot",
    "ShotSet",
    "_application",
    "_nothing",
    "_prepare",
    "_quiet_library_logs",
    "_result_model",
    "_result_view",
    "_wait_for_preview",
    "_wait_for_row",
    "apply_app_theme",
    "build_corpus",
    "build_parser",
    "expected_names",
    "is_blank",
    "log_fixture_lines",
    "main",
    "parse_size",
    "queue_scanned_pages",
    "remove_work",
    "run_shots",
    "settle",
    "shot_name",
]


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
        "--scale",
        type=int,
        choices=SCALES,
        default=DEFAULT_SCALE,
        help="display scale in percent: 100, 125 or 150",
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


def run_shots(
    out: Path,
    lang: str,
    size: tuple[int, int],
    work: Path,
    dark: bool,
    *,
    scale: int = DEFAULT_SCALE,
) -> int:
    """Build the corpus, index it, and write every screenshot. Returns the exit code."""
    os.environ[ENV_DATA_DIR] = str(work / "data")
    os.environ[ENV_QT_PLATFORM] = RENDER_PLATFORM
    os.environ[ENV_QT_SCALE] = scale_factor_text(scale)  # read when the QApplication is created
    _quiet_library_logs()
    docs = work / "docs"
    words = build_corpus(work, docs)
    build_contracts(docs)
    theme = "dark" if dark else "light"
    settings = Settings(roots=(docs,), ui_language=lang, theme=theme)
    config_file = work / "config.toml"
    write_settings(settings, config_file)
    IndexingService(settings).run(RunKind.MANUAL)
    read_contract_fields()
    queue_scanned_pages()
    write_sample_archive(docs)
    write_log_fixture(work / "data" / LOGS_DIR_NAME, date.today())
    seed_agent_apps(config_file)
    app = _application(dark)
    apply_app_theme(app, settings)
    gui = build_gui_container(settings, config_file=config_file, indexer=build_indexer())
    gui.catalog.set_language(lang)
    window = _make_window(gui, on_problems_opened=_nothing)
    _prepare(window, size)
    window.show()
    shots = ShotSet(out=out, lang=lang, dark=dark, scale=scale)
    gui.search.set_query(words.pdf)
    gui.search.run()
    settle(app)
    results = [_capture_tab(app, window, shots, tab) for tab in TAB_IDS]
    results.append(_capture_invoice_detail(app, window, shots))
    results.append(_capture_contracts(app, window, shots))
    results.append(_capture_contract_detail(app, window, shots))
    results.append(_capture_contract_correction(app, window, shots))
    results.append(_capture_contract_word(app, window, gui, shots))
    results.extend(_capture_invoice_pictures(app, window, shots))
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
    results.append(_capture_history(app, window, shots))
    window.close()
    app.processEvents()
    return EXIT_OK if all(results) else EXIT_FAIL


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
        return run_shots(out, args.lang, args.size, work, args.dark, scale=args.scale)
    except DocSearchError as exc:
        sys.stderr.write(f"screenshot run failed: {exc}\n")
        return EXIT_FAIL
    finally:
        if not args.keep and not remove_work(work):
            sys.stderr.write(f"warning: could not remove the work folder {work.name}\n")


if __name__ == "__main__":
    sys.exit(main())
