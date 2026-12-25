"""Take the user-guide pictures of the desktop app on the fictional showcase archive.

Needs the project venv, and Tesseract with ``TESSDATA_PREFIX`` for the scanned document::

    .venv/Scripts/python .claude/skills/docsearch-gui-screenshot/scripts/guide_shots.py \
        --out docs/img/gui --lang en

Writes ``guide-search``, ``guide-overview``, ``guide-invoices``, ``guide-contracts`` and
``guide-log`` (``-en`` is added for English). The archive gets three more things the guide
explains: a few e-invoices, three invoices as PDF files without their XML, and one damaged file.
Exit codes: 0 all written, 1 failed run, 2 bad arguments.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
import tempfile
from collections.abc import Iterable, Sequence
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gui_shots as shots
from PySide6.QtWidgets import QLabel, QSplitter, QWidget
from shot_capture import _save_grab, settle
from shot_contracts import _contracts_page, _open_and_choose
from showcase_stage import DEFAULT_WORK_PARENT, Stage, open_stage
from showcase_text import DOCS, EQUIPMENT, OFFICE_LEASE, SIGNED_ANNEX, Doc

from docsearch import __version__
from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.common.paths import logs_dir
from docsearch.domain.search_spec import MatchType
from docsearch.gui.views.contract_table import TO_CHECK_COLUMN
from docsearch.gui.views.contracts_page import ContractsPage
from docsearch.gui.views.history_card import HistoryCard
from docsearch.gui.views.main_window import TAB_INVOICES, TAB_OVERVIEW
from docsearch_testkit.einvoice_cases import broken_cases, good_cases
from docsearch_testkit.einvoice_pdf import invoice_pdf_bytes
from docsearch_testkit.einvoice_xml import build_xml_bytes
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_gen import generate_invoices

QUERY = "hợp đồng"
WINDOW = (1366, 860)  # shown at its own size in the app's help window, so not larger
SCALE = 100
INVOICE_FOLDER = "Hóa đơn"
INVOICE_SEED = 13
FLAGGED = "broken_10_currency"  # one invoice with a problem mark, recent enough to be in view
# Invoices as PDF files with no XML, taken from the tuning layouts the reader was built on: the
# reader must recognise each one (the Invoices list shows it as a PDF row; see add_pdf_invoices).
PDF_INVOICE_SOURCES = ("inv_letterhead_00.pdf", "inv_two_column_00.pdf", "inv_electronic_00.pdf")
# The contract files of the archive: their text must hold no tax code.
CONTRACT_DOCS = tuple(doc for doc in DOCS if doc.path.startswith("Hợp đồng/"))
PDF_INVOICE_NAME = "Bản in hóa đơn {index}.pdf"
# A tax code: 10 digits, optionally with a branch part of 3 digits, or 13 digits.
TAX_CODE = re.compile(r"(?<!\d)(?:\d{10}(?:-\d{3})?|\d{13})(?!\d)")
PARTIES_COLUMN = 2  # the Parties column of the Contracts list
LIST_PICTURE_HEIGHT = 230  # logical pixels of the contract list in its picture
DAMAGED_FILE = "Biên bản/Biên bản bàn giao thiết bị.pdf"
LOG_LINES = (
    f"INFO docsearch.start: desktop app started: DocSearch {__version__}, Python 3.12, "
    "fictional platform, packaged=True",
    "INFO docsearch.indexing: folder checked: Documents (34 changes)",
    f"INFO docsearch.ocr: page 1 read: {Path(SIGNED_ANNEX.path).name}",
    f"WARNING docsearch.indexing: slow file: {Path(OFFICE_LEASE.path).name}",
    f"ERROR docsearch.indexing: the file cannot be read: {Path(DAMAGED_FILE).name}",
)


def add_guide_files(docs: Path) -> None:
    """Add the e-invoices with their PDF copies, three PDF invoices and the damaged file."""
    folder = docs / INVOICE_FOLDER
    folder.mkdir()
    rng = random.Random(INVOICE_SEED)
    cases = [*good_cases(rng), *(c for c in broken_cases(rng) if c.name == FLAGGED)]
    for case in cases:
        name = f"Hóa đơn {case.invoice.number}"
        (folder / f"{name}.xml").write_bytes(build_xml_bytes(case.invoice, case.layout))
        (folder / f"{name}.pdf").write_bytes(invoice_pdf_bytes(case.invoice))
    add_pdf_invoices(docs)
    (docs / DAMAGED_FILE).write_bytes(b"%PDF-1.7\nthis file was cut off\n")


def add_pdf_invoices(docs: Path) -> None:
    """Add the PDF invoices of ``PDF_INVOICE_SOURCES`` to the invoice folder, without an XML file.

    The generator writes its sidecar files next to the PDFs, so it works in a folder of its own
    inside the work parent, which is removed at once. The copies are the same bytes as the
    generated PDFs: the reader reads them from their text (tuning layouts), so they are listed.
    """
    folder = docs / INVOICE_FOLDER
    with tempfile.TemporaryDirectory(dir=docs.parent) as scratch:
        generated = Path(scratch)
        generate_invoices(generated, per_family=1, scans_per_family=0, splits=(Split.TUNING,))
        for index, source in enumerate(PDF_INVOICE_SOURCES, start=1):
            pdf = generated / Split.TUNING.value / source
            (folder / PDF_INVOICE_NAME.format(index=index)).write_bytes(pdf.read_bytes())


def assert_no_tax_code(texts: Iterable[str]) -> None:
    """Raise when a text of a public picture holds a tax code (invoices and contracts hold them)."""
    if any(TAX_CODE.search(text) for text in texts):
        raise DocSearchError("a tax code would show in the picture")


def _archive_text(doc: Doc) -> list[str]:
    """Every line of the archive text of ``doc``: the page is drawn from it."""
    lines: list[str] = []
    for block in doc.blocks:
        if block.text:
            lines.append(block.text)
        lines.extend(" ".join(row) for row in block.rows)
    return lines


def _picture_texts(page: ContractsPage) -> list[str]:
    """The texts shown by the contract list and the contract pane, as the picture shows them."""
    texts = [label.text() for label in page.detail.findChildren(QLabel)]
    model = page.table.model()
    for row in range(model.rowCount()):
        for column in range(model.columnCount()):
            value = model.data(model.index(row, column))
            texts.append(value if isinstance(value, str) else "")
    return texts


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


def _row_with_parties(page: ContractsPage) -> int | None:
    """The first row of the list that names parties and has a value to check: a main contract."""
    model = page.table.model()
    for row in range(model.rowCount()):
        parties = model.data(model.index(row, PARTIES_COLUMN))
        if parties and model.data(model.index(row, TO_CHECK_COLUMN)):
            return row
    return None


def _give_detail_room(page: ContractsPage) -> None:
    """Drag the splitter between the list and the contract pane up, as a user may do: the list
    keeps its first rows and the pane shows its header and the chosen field whole."""
    for splitter in page.findChildren(QSplitter):
        if splitter.indexOf(page.detail) >= 0:
            total = sum(splitter.sizes())
            splitter.setSizes([LIST_PICTURE_HEIGHT, max(total - LIST_PICTURE_HEIGHT, 0)])
            return
    raise DocSearchError("the contracts page has no splitter above its pane")


def _contract_picture(stage: Stage, out: Path, lang: str) -> None:
    """The Contracts list with a contract open, a value to check chosen and its page beside it.

    The row and the field are chosen the way a user does it. The pane and the list must show no tax
    code, and the archive text of the contract must hold none either (its page is drawn from it).
    """
    page = _contracts_page(stage.window)
    settle(stage.app)
    _give_detail_room(page)
    row = _row_with_parties(page)
    if row is None or not _open_and_choose(stage.app, page, row):
        raise DocSearchError("no contract with parties and a value to check is in the list")
    settle(stage.app)
    assert_no_tax_code(_picture_texts(page))
    assert_no_tax_code(line for doc in CONTRACT_DOCS for line in _archive_text(doc))
    _save(stage, stage.window, out, file_name("contracts", lang))


def take(stage: Stage, out: Path, lang: str) -> None:
    """The five pictures. The log comes last: the indexer is stopped so it writes no more."""
    stage.gui.search.set_match(MatchType.ALL)
    stage.window.search_page.filters.set_advanced_open(True)
    stage.search(QUERY)
    _check_no_invoice(stage)
    stage.select(Path(EQUIPMENT.path).name)
    _save(stage, stage.window, out, file_name("search", lang))
    for screen, tab in (("overview", TAB_OVERVIEW), ("invoices", TAB_INVOICES)):
        stage.window.show_tab(tab)
        _save(stage, stage.window, out, file_name(screen, lang))
    _contract_picture(stage, out, lang)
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
