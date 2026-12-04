# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Page cases for the benchmark: set A (generated, synthetic) and set B (owner's samples).

Set B layout (``$DOCSEARCH_REAL_DATA/ocr_truth/``): for every document a PDF ``<name>.pdf``
and a UTF-8 text ``<name>.txt`` with the corrected text. The text holds one block per page, and
the blocks are separated by a form feed character (U+000C). The number of blocks must equal the
number of pages of the PDF. Set B output is aggregates only; names never leave this module.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

import pymupdf

from docsearch.common.errors import DocSearchError
from docsearch_testkit.ocr_bench.grid import PageCase
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import read_truth

REAL_DATA_ENV = "DOCSEARCH_REAL_DATA"
TRUTH_FOLDER = "ocr_truth"
TRUTH_SUFFIX = ".txt"
PDF_SUFFIX = ".pdf"
PAGE_BREAK = "\f"
SET_A_DIR = "set_a"
SCANS_DIR = "scans"
SET_B_NAME = "set_b"


class BenchDataError(DocSearchError):
    """The benchmark data is missing or does not match its layout. Never names a document."""


def build_set_a(work: Path, count: int, profiles: Sequence[str]) -> list[PageCase]:
    """Generate set A without the coverage block (D-035) and its scans, one folder per profile."""
    set_a = work / SET_A_DIR
    generate_set_a(set_a, count=count, coverage=False)
    scans = work / SCANS_DIR
    generate_scans(set_a, scans, list(profiles))
    return set_a_cases(scans, profiles)


def set_a_cases(scans: Path, profiles: Sequence[str]) -> list[PageCase]:
    """Every page of every scanned PDF, with the truth from its sidecar, profile by profile."""
    cases: list[PageCase] = []
    for profile in profiles:
        for pdf in sorted((scans / profile).rglob(f"*{PDF_SUFFIX}")):
            for unit in read_truth(pdf).units:
                cases.append(PageCase(set_name=profile, page=unit.number, pdf=pdf, truth=unit.text))
    return cases


def real_data_folder(env: Mapping[str, str]) -> Path:
    """The ``ocr_truth`` folder under the real-data root; raises when unset or absent."""
    root = env.get(REAL_DATA_ENV, "").strip()
    if not root:
        raise BenchDataError(f"set {REAL_DATA_ENV} to run on the owner's samples")
    folder = Path(root) / TRUTH_FOLDER
    if not folder.is_dir():
        raise BenchDataError(f"the {TRUTH_FOLDER} folder is missing under {REAL_DATA_ENV}")
    return folder


def set_b_cases(folder: Path) -> list[PageCase]:
    """Read every ``<name>.txt`` / ``<name>.pdf`` pair; one case per page of each PDF."""
    cases: list[PageCase] = []
    for txt in sorted(folder.glob(f"*{TRUTH_SUFFIX}")):
        pdf = txt.with_suffix(PDF_SUFFIX)
        if not pdf.is_file():
            raise BenchDataError("a truth text has no matching PDF")
        blocks = _truth_blocks(txt)
        pages = _page_count(pdf)
        if len(blocks) != pages:
            raise BenchDataError("a truth text has a different number of pages than its PDF")
        cases.extend(
            PageCase(set_name=SET_B_NAME, page=number, pdf=pdf, truth=block)
            for number, block in enumerate(blocks, start=1)
        )
    if not cases:
        raise BenchDataError(f"no truth pairs found in the {TRUTH_FOLDER} folder")
    return cases


def _truth_blocks(txt: Path) -> list[str]:
    try:
        text = txt.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise BenchDataError("a truth text is not UTF-8") from exc
    return text.strip().split(PAGE_BREAK)


def _page_count(pdf: Path) -> int:
    with pymupdf.open(str(pdf)) as document:
        return int(document.page_count)
