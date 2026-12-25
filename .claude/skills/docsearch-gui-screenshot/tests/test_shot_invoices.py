"""Tests for the PDF invoice pictures (M15-T36): the synthetic PDF invoices of the corpus,
with a scan only when OCR data is set, and the order of the four pictures. No window is opened."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import cast

import pytest
from PySide6.QtWidgets import QApplication

from docsearch.gui.views.main_window import MainWindow

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_corpus  # noqa: E402 - the harness lives in ../scripts, not in an importable package
import shot_invoices  # noqa: E402 - the harness lives in ../scripts, not in an importable package
from shot_base import (  # noqa: E402 - same reason as above
    INVOICE_FOLDER,
    TESSDATA_ENV,
    ShotSet,
)


def _pdfs(root: Path) -> list[Path]:
    return sorted((root / INVOICE_FOLDER).rglob("*.pdf"))


def test_the_invoice_corpus_is_text_pdfs_when_ocr_data_is_not_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(TESSDATA_ENV, raising=False)
    shot_corpus.build_invoices(tmp_path)
    pdfs = _pdfs(tmp_path)
    assert pdfs
    assert not any("scans" in path.parts for path in pdfs)


def test_the_invoice_corpus_adds_a_scan_when_ocr_data_is_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(TESSDATA_ENV, "fictional-tessdata")
    shot_corpus.build_invoices(tmp_path)
    assert any("scans" in path.parts for path in _pdfs(tmp_path))


def test_the_invoice_pictures_run_in_order_list_record_open_record_correction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def recorder(label: str) -> object:
        def capture(app: QApplication, window: MainWindow, shots: ShotSet) -> bool:
            calls.append(label)
            return True

        return capture

    monkeypatch.setattr(shot_invoices, "_capture_invoice_list", recorder("list"))
    monkeypatch.setattr(shot_invoices, "_capture_invoice_record_open", recorder("record-open"))
    monkeypatch.setattr(shot_invoices, "_capture_invoice_record", recorder("record"))
    monkeypatch.setattr(shot_invoices, "_capture_invoice_correction", recorder("correction"))
    results = shot_invoices._capture_invoice_pictures(
        cast(QApplication, None), cast(MainWindow, None), cast(ShotSet, None)
    )
    assert calls == ["list", "record-open", "record", "correction"]
    assert results == [True, True, True, True]
