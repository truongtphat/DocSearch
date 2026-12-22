"""Which result the preview pictures may show: never a generated e-invoice (M14-T26)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_capture  # noqa: E402 - the harness lives in ../scripts, not in an importable package
from shot_base import DOCX_SUFFIX, EINVOICE_FOLDER, PDF_SUFFIX  # noqa: E402 - same folder

pytestmark = pytest.mark.gui

DOCS = Path("docs")


@pytest.mark.parametrize(
    ("path", "suffix", "allowed"),
    [
        (DOCS / "text" / "a.pdf", PDF_SUFFIX, True),
        (DOCS / "text" / "A.PDF", PDF_SUFFIX, True),
        (DOCS / "word" / "a.docx", DOCX_SUFFIX, True),
        (DOCS / "word" / "a.docx", PDF_SUFFIX, False),
        (DOCS / EINVOICE_FOLDER / "good" / "a.pdf", PDF_SUFFIX, False),
        (DOCS / EINVOICE_FOLDER / "broken" / "a.pdf", PDF_SUFFIX, False),
    ],
)
def test_an_einvoice_is_never_previewed(path: Path, suffix: str, allowed: bool) -> None:
    assert shot_capture._may_preview(path, suffix) is allowed
