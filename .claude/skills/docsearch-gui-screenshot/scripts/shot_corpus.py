"""Fictional corpus, index queue, log and archive fixtures of the screenshot tool (M14-T20 split).

Everything here writes into the temp work folder of one run: the synthetic documents, the queue of
scanned pages, the log file, the agent apps and the sample ZIP. No user folder is touched.
"""

from __future__ import annotations

import os
import shutil
from datetime import date
from pathlib import Path

from shot_base import (
    CONTRACT_FOLDER,
    CONTRACT_PER_FAMILY,
    CONTRACT_SEED,
    CORPUS_SEED,
    CORRUPT_BYTES,
    CORRUPT_NAME,
    DOCUMENT_SUFFIXES,
    DOCX_COUNT,
    EINVOICE_FOLDER,
    EINVOICE_SEED,
    INVOICE_FOLDER,
    INVOICE_PER_FAMILY,
    INVOICE_SEED,
    LOG_PID,
    MIN_WORD_CHARS,
    SAMPLE_ARCHIVE_FOLDER,
    SAMPLE_ARCHIVE_NAME,
    SAMPLE_ARCHIVE_TEXT,
    SCAN_PROFILE,
    SCAN_SEED,
    SHOT_APP,
    SHOT_APP_VERSION,
    SHOT_PENDING_APP,
    SHOT_PENDING_VERSION,
    TESSDATA_ENV,
    TEXT_PDF_COUNT,
    SampleWords,
)

from docsearch.common.errors import DocSearchError
from docsearch.common.logging import log_file_name
from docsearch.config.settings import Settings
from docsearch.domain.agent import WARNING_VERSION
from docsearch.domain.enums import FileState
from docsearch.gui.container import config_loader, config_saver
from docsearch.index.repositories import FileRepository
from docsearch.jobs.queue import OcrJobQueue, SystemClock
from docsearch.services.agent_access import AgentAccessService
from docsearch.services.container import build_field_pass, preview_parts
from docsearch.services.indexing import open_default_index
from docsearch_testkit.archives import write_zip
from docsearch_testkit.contract_gen import generate_contracts
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.einvoice_gen import generate_einvoices
from docsearch_testkit.field_truth import Split
from docsearch_testkit.invoice_gen import generate_invoices
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import read_truth
from docsearch_testkit.xlsx_gen import generate_xlsx_set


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
    build_invoices(docs)
    return SampleWords(pdf=_sample_word(text_pdfs[0]), docx=_sample_word(word_docs[0]))


def build_contracts(docs: Path) -> None:
    """Fictional contracts (one per family, no scans) under ``docs``; the field pass reads them.

    The generator writes its sidecar truth files next to the documents; the indexer skips them.
    """
    generate_contracts(
        docs / CONTRACT_FOLDER,
        seed=CONTRACT_SEED,
        per_family=CONTRACT_PER_FAMILY,
        scans_per_family=0,
        splits=(Split.TUNING,),
    )


def build_invoices(docs: Path) -> None:
    """Fictional PDF invoices (text layer; a scan too when OCR data is set) under ``docs``.

    The tuning split only. The e-invoices of ``build_corpus`` also carry PDF twins, so an XML
    invoice hides its PDF in the list. The field pass reads these records after indexing.
    """
    scans = 1 if os.environ.get(TESSDATA_ENV, "").strip() else 0
    generate_invoices(
        docs / INVOICE_FOLDER,
        seed=INVOICE_SEED,
        per_family=INVOICE_PER_FAMILY,
        scans_per_family=scans,
        splits=(Split.TUNING,),
    )


def read_contract_fields() -> None:
    """Run the field pass once, as the daemon does after indexing (no OCR, no daemon started)."""
    build_field_pass(preview_parts(Settings())).run()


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
