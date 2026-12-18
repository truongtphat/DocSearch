"""Bundled fonts (M14-T01, D-103): they load, fall back to Segoe UI, and cover Vietnamese."""

from __future__ import annotations

import hashlib
import logging
import shutil
from pathlib import Path

import pytest
from PySide6.QtGui import QFontDatabase, QRawFont
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from docsearch.gui.theme.fonts import FALLBACK_FAMILY, FONT_FILES, font_folder, load_fonts

LOGGER_NAME = "docsearch.gui.theme.fonts"
OFL_TEXTS = ("OFL-BeVietnamPro.txt", "OFL-Inter.txt")
# Stacked diacritics used in Vietnamese: each must be a glyph in every bundled font file.
VIETNAMESE_CHARS = "Ệổữậặ"
REAL_FOLDER = font_folder()


@pytest.fixture
def app(qtbot: QtBot) -> QApplication:
    """The one QApplication of the test session (pytest-qt creates it offscreen)."""
    instance = QApplication.instance()
    assert isinstance(instance, QApplication)
    return instance


def _sha256sums() -> dict[str, str]:
    """``SHA256SUMS`` as a mapping of file name to hex digest."""
    sums: dict[str, str] = {}
    for line in (REAL_FOLDER / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        sums[name] = digest
    return sums


def _font_log_records(caplog: pytest.LogCaptureFixture) -> list[logging.LogRecord]:
    return [record for record in caplog.records if record.name == LOGGER_NAME]


def test_all_six_files_exist_and_hashes_match_sha256sums(app: QApplication) -> None:
    sums = _sha256sums()

    assert len(FONT_FILES) == 6
    assert set(sums) == set(FONT_FILES)
    for name in FONT_FILES:
        digest = hashlib.sha256((REAL_FOLDER / name).read_bytes()).hexdigest()
        assert digest == sums[name], name
    for name in OFL_TEXTS:
        assert (REAL_FOLDER / name).stat().st_size > 0, name


def test_load_fonts_registers_both_families(app: QApplication) -> None:
    result = load_fonts(QFontDatabase())

    assert result.ui == "Be Vietnam Pro"
    assert result.numbers == "Inter"
    assert result.missing == ()
    assert set(result.loaded) == set(FONT_FILES)
    families = QFontDatabase.families()
    assert "Be Vietnam Pro" in families
    assert "Inter" in families


def test_missing_folder_falls_back_to_segoe_ui_with_one_log_line(
    app: QApplication, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    empty = tmp_path / "no-fonts"
    empty.mkdir()

    with caplog.at_level(logging.DEBUG, logger=LOGGER_NAME):
        result = load_fonts(QFontDatabase(), empty)

    assert result.ui == FALLBACK_FAMILY
    assert result.numbers == FALLBACK_FAMILY
    assert result.loaded == ()
    assert result.missing == FONT_FILES
    records = _font_log_records(caplog)
    assert len(records) == 1
    assert records[0].levelno == logging.WARNING
    assert "Inter-Regular.ttf" in records[0].getMessage()


def test_broken_file_falls_back_for_that_family_only(app: QApplication, tmp_path: Path) -> None:
    folder = tmp_path / "fonts"
    shutil.copytree(REAL_FOLDER, folder)
    (folder / "Inter-Medium.ttf").write_bytes(b"not a font file")

    result = load_fonts(QFontDatabase(), folder)

    assert result.numbers == FALLBACK_FAMILY
    assert result.ui == "Be Vietnam Pro"
    assert result.missing == ("Inter-Medium.ttf",)


@pytest.mark.parametrize("name", FONT_FILES)
def test_vietnamese_stacked_diacritics_are_in_the_fonts(app: QApplication, name: str) -> None:
    raw = QRawFont(str(REAL_FOLDER / name), 12.0)

    assert raw.familyName() in ("Be Vietnam Pro", "Inter")
    for char in VIETNAMESE_CHARS:
        assert raw.supportsCharacter(ord(char)), (name, char)
