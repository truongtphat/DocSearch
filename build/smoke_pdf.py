"""Write one synthetic PDF for the packaged-app smoke test (M6-T09). Not shipped.

Usage: ``python build/smoke_pdf.py <folder>`` (run with the project venv, which has PyMuPDF).
The text is fictional and is the only content of the file.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pymupdf

SMOKE_FILE_NAME = "smoke-sample.pdf"
SMOKE_TEXT = "Smoke sample: the quick brown fox jumps over the lazy dog."


def write_smoke_pdf(folder: Path) -> Path:
    """Create ``folder/smoke-sample.pdf`` with one page of synthetic text and return its path."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / SMOKE_FILE_NAME
    document = pymupdf.open()
    try:
        page = document.new_page()
        page.insert_text((72, 72), SMOKE_TEXT, fontname="helv", fontsize=12)
        document.save(target)
    finally:
        document.close()
    return target


def main(argv: list[str]) -> int:
    """Entry point: one argument, the output folder."""
    if len(argv) != 2:
        sys.stderr.write("usage: smoke_pdf.py <folder>\n")
        return 2
    write_smoke_pdf(Path(argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
