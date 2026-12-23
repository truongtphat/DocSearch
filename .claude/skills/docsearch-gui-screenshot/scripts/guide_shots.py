"""Take the user-guide pictures of the desktop app on the fictional showcase archive.

Needs the project venv, and Tesseract with ``TESSDATA_PREFIX`` for the scanned document::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/guide_shots.py \
        --out docs/img/gui --lang en

Writes ``guide-search``, ``guide-overview``, ``guide-invoices`` and ``guide-log`` (``-en`` is added
for English). The archive gets two more things the guide explains: a few e-invoices and one
damaged file. Exit codes: 0 all written, 1 failed run, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import random
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots
from PySide6.QtWidgets import QWidget
from shot_capture import _save_grab
from showcase_stage import DEFAULT_WORK_PARENT, Stage, open_stage
from showcase_text import EQUIPMENT, OFFICE_LEASE, SIGNED_ANNEX

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.common.paths import logs_dir
from docsearch.domain.search_spec import MatchType
from docsearch.gui.views.history_card import HistoryCard
from docsearch.gui.views.main_window import TAB_INVOICES, TAB_OVERVIEW
from docsearch_testkit.einvoice_cases import broken_cases, good_cases
from docsearch_testkit.einvoice_pdf import invoice_pdf_bytes
from docsearch_testkit.einvoice_xml import build_xml_bytes

QUERY = "hợp đồng"
WINDOW = (1366, 860)  # shown at its own size in the app's help window, so not larger
SCALE = 100
INVOICE_FOLDER = "Hóa đơn"
INVOICE_SEED = 13
FLAGGED = "broken_10_currency"  # one invoice with a problem mark, recent enough to be in view
DAMAGED_FILE = "Biên bản/Biên bản bàn giao thiết bị.pdf"
LOG_LINES = (
    "INFO docsearch.start: desktop app started: DocSearch 1.0.0, Python 3.12, fictional platform, "
    "packaged=True",
    "INFO docsearch.indexing: folder checked: Documents (34 changes)",
    f"INFO docsearch.ocr: page 1 read: {Path(SIGNED_ANNEX.path).name}",
    f"WARNING docsearch.indexing: slow file: {Path(OFFICE_LEASE.path).name}",
    f"ERROR docsearch.indexing: the file cannot be read: {Path(DAMAGED_FILE).name}",
)


def add_guide_files(docs: Path) -> None:
    """Add the e-invoices with their PDF copies, and the damaged file, to the archive."""
    folder = docs / INVOICE_FOLDER
    folder.mkdir()
    rng = random.Random(INVOICE_SEED)
    cases = [*good_cases(rng), *(c for c in broken_cases(rng) if c.name == FLAGGED)]
    for case in cases:
        name = f"Hóa đơn {case.invoice.number}"
        (folder / f"{name}.xml").write_bytes(build_xml_bytes(case.invoice, case.layout))
        (folder / f"{name}.pdf").write_bytes(invoice_pdf_bytes(case.invoice))
    (docs / DAMAGED_FILE).write_bytes(b"%PDF-1.7\nthis file was cut off\n")


def file_name(screen: str, lang: str) -> str:
    """The picture name the guides use: Vietnamese has no suffix."""
    return f"guide-{screen}{'' if lang == 'vi' else f'-{lang}'}.png"


def write_log(folder: Path, day: date) -> None:
    """A short log of ``day`` in the app's format; the real one names this computer's folders."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = [f"{day} 09:{4 * i:02d}:00,000 [1234] {line}" for i, line in enumerate(LOG_LINES)]
    (folder / log_file_name(day)).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _save(stage: Stage, widget: QWidget, out: Path, name: str) -> None:
    if not _save_grab(stage.app, widget, out, name):
        raise DocSearchError(f"{name} was not written")


def _check_no_invoice(stage: Stage) -> None:
    """Invoices hold tax codes with a correct check digit; none may show in a public picture."""
    model = shots._result_model(shots._result_view(stage.window))
    for row in range(model.rowCount()):
        hit = model.hit_at(row)
        if hit is not None and INVOICE_FOLDER in hit.file_path.parts:
            raise DocSearchError("an e-invoice is in the search results of the picture")


def take(stage: Stage, out: Path, lang: str) -> None:
    """The four pictures. The log comes last: the indexer is stopped so it writes no more."""
    stage.gui.search.set_match(MatchType.ALL)
    stage.window.search_page.filters.set_advanced_open(True)
    stage.search(QUERY)
    _check_no_invoice(stage)
    stage.select(Path(EQUIPMENT.path).name)
    _save(stage, stage.window, out, file_name("search", lang))
    for screen, tab in (("overview", TAB_OVERVIEW), ("invoices", TAB_INVOICES)):
        stage.window.show_tab(tab)
        _save(stage, stage.window, out, file_name(screen, lang))
    stage.gui.indexer.stop()
    write_log(logs_dir(), date.today())
    stage.window.show_tab(TAB_OVERVIEW)
    card = stage.window.findChild(HistoryCard)
    if card is None:
        raise DocSearchError("the overview has no history card")
    card.open_log()
    log_window = card.log_window()
    if log_window is None:
        raise DocSearchError("the log window did not open")
    _save(stage, log_window, out, file_name("log", lang))
    log_window.close()


def build_parser() -> argparse.ArgumentParser:
    """The command line of the guide picture tool."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, required=True, help="folder for the PNG files")
    parser.add_argument("--lang", choices=shots.LANGUAGES, default="vi", help="UI language")
    parser.add_argument(
        "--work-parent", type=Path, default=DEFAULT_WORK_PARENT, help="folder for the temp archive"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the tool; returns the process exit code."""
    args = build_parser().parse_args(argv)
    out: Path = args.out
    out.mkdir(parents=True, exist_ok=True)
    try:
        with open_stage(
            args.work_parent, args.lang, size=WINDOW, scale=SCALE, extras=add_guide_files
        ) as stage:
            take(stage, out, args.lang)
    except DocSearchError as exc:
        sys.stderr.write(f"guide pictures failed: {exc}\n")
        return shots.EXIT_FAIL
    return shots.EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
