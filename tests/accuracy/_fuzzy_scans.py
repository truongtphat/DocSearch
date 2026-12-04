"""Set A scans as an OCR-typo corpus for fuzzy search tests (M3-T10). All text is synthetic.

Scanned pages are generated from the set A text PDFs (``clean_300`` and ``office_scan`` profiles).
Tesseract is not needed: the "OCR output" of a page is its ground-truth text with one letter
changed in every word of four letters or more, which is how a single-character OCR error looks.
Words under four letters are left alone (they are matched exactly). Diacritics are left alone,
because search folds them anyway.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from docsearch.domain.enums import FileKind, TextSource
from docsearch.index.db import IndexConnection
from docsearch.index.migrate import open_migrated_index
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import read_truth
from tests.unit.search._index_seed import add_file, local_ns, make_page

PROFILES: tuple[str, ...] = ("clean_300", "office_scan")
MIN_WORD = 4
_LETTERS = re.compile(r"[^\W\d_]+")
ROOT = Path("D:\\Tai lieu\\scans")


@dataclass(frozen=True)
class ScanPage:
    """One page of a scanned document: its file, page number, true text and fake OCR text."""

    file: Path
    number: int
    truth: str
    ocr: str


def typo_word(word: str) -> str:
    """The word with its middle letter replaced; the rest, and the length, are unchanged."""
    middle = len(word) // 2
    replacement = "x" if word[middle].lower() != "x" else "z"
    return word[:middle] + replacement + word[middle + 1 :]


def fake_ocr(text: str) -> str:
    """The text with every long word given a single-letter error."""

    def fix(match: re.Match[str]) -> str:
        word = match.group(0)
        return typo_word(word) if len(word) >= MIN_WORD else word

    return _LETTERS.sub(fix, text)


def typo_candidates(text: str) -> tuple[str, ...]:
    """Distinct words of ``text`` that get a typo, in order of first appearance."""
    words = (match.group(0) for match in _LETTERS.finditer(text))
    return tuple(dict.fromkeys(word for word in words if len(word) >= MIN_WORD))


def _scanned_pdfs(scans: Path) -> list[Path]:
    return sorted(path for profile in PROFILES for path in (scans / profile).rglob("*.pdf"))


def scan_pages(scans: Path) -> list[ScanPage]:
    """Every page of every scanned document, with its truth and fake OCR text."""
    pages: list[ScanPage] = []
    for pdf in _scanned_pdfs(scans):
        rel = pdf.relative_to(scans)
        truth = read_truth(pdf)
        for unit in truth.units:
            ocr = fake_ocr(unit.text)
            pages.append(ScanPage(ROOT / rel, unit.number, unit.text, ocr))
    assert pages, "no scanned pages with truth sidecars were generated"
    return pages


def generate_corpus(base: Path, *, documents: int, seed: int) -> tuple[Path, Path]:
    """Write set A text PDFs and their scans under ``base``; return (set A, scans) folders."""
    set_a = base / "set_a"
    scans = base / "scans"
    generate_set_a(set_a, count=documents, seed=seed, coverage=False)
    generate_scans(set_a, scans, list(PROFILES), seed=seed)
    return set_a, scans


def index_pages(db_path: Path, pages: list[ScanPage]) -> None:
    """Store every scanned page as OCR text, one file per scanned document."""
    conn: IndexConnection = open_migrated_index(db_path)
    try:
        by_file: dict[Path, list[ScanPage]] = {}
        for page in pages:
            by_file.setdefault(page.file, []).append(page)
        for index, (file, file_pages) in enumerate(sorted(by_file.items())):
            add_file(
                conn,
                file,
                kind=FileKind.PDF,
                mtime_ns=local_ns(2024, 1, 1 + index % 27),
                pages=[
                    make_page(page.number, page.ocr, source=TextSource.OCR, confidence=0.9)
                    for page in file_pages
                ],
            )
    finally:
        conn.close()
