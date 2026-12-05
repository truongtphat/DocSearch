"""Packaged-build behaviour: resource folder, bundled tessdata and Tesseract, indexer command.

The frozen state is faked with ``sys.frozen`` / ``sys._MEIPASS`` (monkeypatched); no PyInstaller
run happens here (``tests/test_build_config.py`` checks the build files statically).
"""

from __future__ import annotations

import shutil
import sys
from dataclasses import replace
from pathlib import Path

import pytest

import docsearch.ocr.base as ocr_base
from docsearch.common.paths import cli_program, resource_dir
from docsearch.config.settings import Settings
from docsearch.gui.i18n import discover_languages
from docsearch.gui.indexer_process import indexer_command
from docsearch.ocr.base import (
    TESSDATA_ENV,
    OcrUnavailableError,
    default_tessdata_dir,
    find_tesseract_exe,
    osd_tessdata_args,
)
from docsearch.services.container import build_preview_service

PACKAGE_DIR = Path(__file__).resolve().parents[2] / "src" / "docsearch"


@pytest.fixture
def packaged(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Pretend to be a PyInstaller build unpacked at ``tmp_path/_internal``; return that folder."""
    bundle = tmp_path / "_internal"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(bundle), raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "DocSearch.exe"))
    monkeypatch.delenv(TESSDATA_ENV, raising=False)
    return bundle


@pytest.fixture
def from_source(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pretend to run from the source tree (no ``sys.frozen``)."""
    monkeypatch.delattr(sys, "frozen", raising=False)
    monkeypatch.delenv(TESSDATA_ENV, raising=False)


def test_resource_dir_from_source_is_the_package_folder(from_source: None) -> None:
    assert resource_dir() == PACKAGE_DIR
    assert (resource_dir() / "gui" / "i18n" / "en.toml").is_file()


def test_resource_dir_when_frozen_is_the_package_folder_in_the_bundle(packaged: Path) -> None:
    assert resource_dir() == packaged / "docsearch"


def test_resource_dir_when_frozen_without_meipass_uses_the_program_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.delattr(sys, "_MEIPASS", raising=False)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "DocSearch.exe"))

    assert resource_dir() == tmp_path / "docsearch"


def test_resource_cli_program_is_next_to_the_gui_program_when_frozen(packaged: Path) -> None:
    assert cli_program().name == "docsearch-cli.exe"
    assert cli_program().parent == Path(sys.executable).parent


def test_resource_i18n_is_read_from_the_bundle_when_frozen(packaged: Path) -> None:
    folder = packaged / "docsearch" / "gui" / "i18n"
    folder.mkdir(parents=True)
    source = PACKAGE_DIR / "gui" / "i18n"
    for name in ("en.toml", "vi.toml"):
        shutil.copy(source / name, folder / name)

    assert set(discover_languages()) == {"en", "vi"}


def test_tessdata_default_when_frozen_is_the_bundled_model_folder(packaged: Path) -> None:
    assert default_tessdata_dir("best") == packaged / "docsearch" / "tessdata" / "best"
    assert default_tessdata_dir("fast") == packaged / "docsearch" / "tessdata" / "fast"


def test_tessdata_prefix_overrides_the_bundled_folder(
    packaged: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(TESSDATA_ENV, str(packaged / "elsewhere"))

    assert default_tessdata_dir("fast") is None


def test_tessdata_default_from_source_is_none(from_source: None) -> None:
    assert default_tessdata_dir("fast") is None


def test_tessdata_osd_args_when_frozen_use_the_bundled_fast_folder(packaged: Path) -> None:
    expected = str(packaged / "docsearch" / "tessdata" / "fast")

    assert osd_tessdata_args() == ("--tessdata-dir", expected)


def test_tessdata_osd_args_from_source_are_empty(from_source: None) -> None:
    assert osd_tessdata_args() == ()


def test_tesseract_bundled_program_is_used_when_frozen(
    packaged: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe = packaged / "docsearch" / "tesseract" / "tesseract.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    monkeypatch.setattr(ocr_base.shutil, "which", lambda name: "C:/elsewhere/tesseract.exe")

    assert find_tesseract_exe(None) == exe


def test_tesseract_missing_bundled_program_falls_back_to_path_when_frozen(
    packaged: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ocr_base.shutil, "which", lambda name: "C:/path/tesseract.exe")

    assert find_tesseract_exe(None) == Path("C:/path/tesseract.exe")


def test_tesseract_none_installed_is_unavailable(
    from_source: None, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(ocr_base.shutil, "which", lambda name: None)
    monkeypatch.setattr(ocr_base, "DEFAULT_TESSERACT_EXECUTABLE", tmp_path / "missing.exe")

    with pytest.raises(OcrUnavailableError):
        find_tesseract_exe(None)


def test_indexer_command_when_frozen_runs_the_cli_program(packaged: Path) -> None:
    assert indexer_command(["index", "--daemon"]) == [
        str(cli_program()),
        "index",
        "--daemon",
    ]


def test_indexer_command_from_source_runs_the_module(from_source: None) -> None:
    assert indexer_command(["index", "--daemon"]) == [
        sys.executable,
        "-m",
        "docsearch",
        "index",
        "--daemon",
    ]


def test_tessdata_model_setting_selects_the_bundled_folder_for_preview(packaged: Path) -> None:
    settings = replace(Settings(), tessdata_model="best")

    service = build_preview_service(settings)

    assert service._ocr_settings.tessdata_dir == packaged / "docsearch" / "tessdata" / "best"
