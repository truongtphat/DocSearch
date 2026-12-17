"""The OCR availability probe tells a missing program from missing language data (M13-T17).

The probe never reads a page: these tests use an empty fake program file and fake language
files in a temporary folder. The environment is cleared of TESSDATA_PREFIX so that the
result does not depend on the machine.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from docsearch.ocr.availability import LANGUAGE_DATA_MISSING, TESSERACT_MISSING, unavailable_reason
from docsearch.ocr.base import OcrError, OcrSettings


@pytest.fixture(autouse=True)
def no_tessdata_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TESSDATA_PREFIX", raising=False)


@pytest.fixture
def exe(tmp_path: Path) -> Path:
    program = tmp_path / "tesseract.exe"
    program.write_bytes(b"")
    return program


@pytest.fixture
def tessdata(tmp_path: Path) -> Path:
    folder = tmp_path / "tessdata"
    folder.mkdir()
    return folder


def _settings(exe: Path | None, tessdata: Path | None, languages: str = "vie+eng") -> OcrSettings:
    return OcrSettings(languages=languages, tessdata_dir=tessdata, tesseract_exe=exe)


def test_missing_program_is_reported_as_tesseract_missing(tmp_path: Path, tessdata: Path) -> None:
    settings = _settings(tmp_path / "not-installed.exe", tessdata)

    assert unavailable_reason(settings) == TESSERACT_MISSING


def test_missing_language_file_is_reported_as_language_data_missing(
    exe: Path, tessdata: Path
) -> None:
    (tessdata / "eng.traineddata").write_bytes(b"")

    assert unavailable_reason(_settings(exe, tessdata)) == LANGUAGE_DATA_MISSING


def test_no_language_folder_is_reported_as_language_data_missing(exe: Path) -> None:
    assert unavailable_reason(_settings(exe, None)) == LANGUAGE_DATA_MISSING


def test_program_and_every_language_file_present_is_available(exe: Path, tessdata: Path) -> None:
    (tessdata / "vie.traineddata").write_bytes(b"")
    (tessdata / "eng.traineddata").write_bytes(b"")

    assert unavailable_reason(_settings(exe, tessdata)) is None


def test_missing_program_wins_over_missing_language_data(tmp_path: Path, tessdata: Path) -> None:
    settings = _settings(tmp_path / "not-installed.exe", tessdata)

    assert unavailable_reason(settings) == TESSERACT_MISSING


def test_empty_language_code_is_a_configuration_error(exe: Path, tessdata: Path) -> None:
    (tessdata / "vie.traineddata").write_bytes(b"")

    with pytest.raises(OcrError):
        unavailable_reason(_settings(exe, tessdata, languages="vie+"))
