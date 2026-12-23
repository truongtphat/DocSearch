"""Tests for the indexed showcase archive."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.domain.enums import FileState
from docsearch.services.container import build_container

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import showcase_stage  # noqa: E402 - the harness lives in ../scripts, not in a package
from showcase_text import DOCS  # noqa: E402

pytestmark = pytest.mark.gui


def test_stage_refuses_a_folder_it_did_not_make(tmp_path: Path) -> None:
    kept = tmp_path / showcase_stage.ARCHIVE_FOLDER / "mine.txt"
    kept.parent.mkdir()
    kept.write_text("keep", encoding="utf-8")
    with pytest.raises(DocSearchError), showcase_stage.indexed_archive(tmp_path, "en"):
        pass
    assert kept.read_text(encoding="utf-8") == "keep"


@pytest.mark.ocr
def test_the_scanned_document_is_read_by_ocr(tmp_path: Path) -> None:
    if not showcase_stage.ocr_ready():
        pytest.skip("needs Tesseract and TESSDATA_PREFIX")
    with showcase_stage.indexed_archive(tmp_path, "en") as (settings, _config):
        states = build_container(settings).status.snapshot().files_by_state
    assert states.get(FileState.OCR_PENDING, 0) == 0
    assert states[FileState.COMPLETE] == len(DOCS) + 1
