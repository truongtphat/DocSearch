"""Image-only copies of generated PDFs, shared by the contract and invoice sets (M15-T19).

``make_scan`` writes the scan of a text PDF and removes the scan helper's truth sidecars
afterwards, so the caller writes only its own fields sidecar. ``drop_random_id`` rewrites a
scan without PyMuPDF's random trailer ID, so the same seed gives the same bytes. Content is
never logged.
"""

# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pymupdf

from docsearch_testkit.pdf_bytes import save_pdf
from docsearch_testkit.scan_gen import Profile, make_scanned_copy
from docsearch_testkit.truth import TruthFile, TruthUnit, truth_path, write_truth


def make_scan(
    pdf: Path, scan_doc: Path, pages: Sequence[str], profile: Profile, doc_seed: int
) -> None:
    """Scan ``pdf`` into ``scan_doc``; ``pages`` holds the text of each page, one string each.

    The scan helper needs a truth sidecar of the source; it is removed afterwards, and so is
    the sidecar the helper writes next to the scan.
    """
    units = tuple(TruthUnit(number=number, text=text) for number, text in enumerate(pages, 1))
    write_truth(pdf, TruthFile(file=pdf.name, kind="pdf", units=units, seed=doc_seed))
    try:
        make_scanned_copy(pdf, scan_doc, profile, seed=doc_seed)
    finally:
        truth_path(pdf).unlink(missing_ok=True)
        truth_path(scan_doc).unlink(missing_ok=True)
    drop_random_id(scan_doc)


def drop_random_id(path: Path) -> None:
    """Rewrite a scan without PyMuPDF's random trailer ID, so the same seed gives the same bytes."""
    path.write_bytes(save_pdf(pymupdf.open(str(path))))
