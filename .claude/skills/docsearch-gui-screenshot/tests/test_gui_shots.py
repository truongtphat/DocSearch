"""Tests for the GUI screenshot tool (M8-T08): arguments, blank detection, one end-to-end run."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest
from PySide6.QtGui import QColor, QImage

from docsearch.services.log_parse import parse_lines

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import gui_shots  # noqa: E402 - the harness lives in ../scripts, not in an importable package

pytestmark = pytest.mark.gui

EXPECTED_FILES = (
    "vi-overview.png",
    "vi-search.png",
    "vi-invoices.png",
    "vi-overview-lower.png",
    "vi-log-window.png",
    "vi-invoices-detail.png",
    "vi-contracts.png",
    "vi-contracts-detail.png",
    "vi-contracts-correction.png",
    "vi-contracts-word.png",
    "vi-invoices-mixed.png",
    "vi-invoices-record-open.png",
    "vi-invoices-record.png",
    "vi-invoices-record-correction.png",
    "vi-settings-general.png",
    "vi-settings-folders.png",
    "vi-settings-scans.png",
    "vi-settings-agents.png",
    "vi-settings-it.png",
    "vi-wizard-language.png",
    "vi-wizard-folders.png",
    "vi-wizard-start.png",
    "vi-archives.png",
    "vi-agent-warning.png",
    "vi-agent-text-warning.png",
    "vi-agent-connect.png",
    "vi-search-preview-pdf.png",
    "vi-search-preview-word.png",
    "vi-search-advanced.png",
    "vi-search-history.png",
)
EXPECTED_DARK_FILES = (
    "vi-overview-dark.png",
    "vi-search-dark.png",
    "vi-invoices-dark.png",
    "vi-overview-lower-dark.png",
    "vi-log-window-dark.png",
    "vi-invoices-detail-dark.png",
    "vi-contracts-dark.png",
    "vi-contracts-detail-dark.png",
    "vi-contracts-correction-dark.png",
    "vi-contracts-word-dark.png",
    "vi-invoices-mixed-dark.png",
    "vi-invoices-record-open-dark.png",
    "vi-invoices-record-dark.png",
    "vi-invoices-record-correction-dark.png",
    "vi-settings-general-dark.png",
    "vi-settings-folders-dark.png",
    "vi-settings-scans-dark.png",
    "vi-settings-agents-dark.png",
    "vi-settings-it-dark.png",
    "vi-wizard-language-dark.png",
    "vi-wizard-folders-dark.png",
    "vi-wizard-start-dark.png",
    "vi-archives-dark.png",
    "vi-agent-warning-dark.png",
    "vi-agent-text-warning-dark.png",
    "vi-agent-connect-dark.png",
    "vi-search-preview-pdf-dark.png",
    "vi-search-preview-word-dark.png",
    "vi-search-advanced-dark.png",
    "vi-search-history-dark.png",
)
# The tabs follow the requested size; the dialogs keep their own size.
TAB_SUFFIXES = ("-overview.png", "-search.png", "-invoices.png")
E2E_WIDTH = 800
E2E_HEIGHT = 600
# A whole run measured about 30 s (with the two preview screens); 300 s leaves room for a slow
# disk and for Word starting on the Word preview.
E2E_TIMEOUT_S = 300
IMAGE_W = 40
IMAGE_H = 30


def _solid(colour: QColor) -> QImage:
    image = QImage(IMAGE_W, IMAGE_H, QImage.Format.Format_ARGB32)
    image.fill(colour)
    return image


@pytest.mark.parametrize(("text", "expected"), [("800x600", (800, 600)), ("1366X768", (1366, 768))])
def test_parse_size_accepts_width_by_height(text: str, expected: tuple[int, int]) -> None:
    assert gui_shots.parse_size(text) == expected


@pytest.mark.parametrize("text", ["800", "axb", "800x", "x600", "100x100", "9000x600", "800x600x1"])
def test_parse_size_rejects_bad_text(text: str) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        gui_shots.parse_size(text)


def test_bad_size_is_a_usage_error_with_exit_code_2() -> None:
    with pytest.raises(SystemExit) as caught:
        gui_shots.build_parser().parse_args(["--size", "bad"])
    assert caught.value.code == 2


def test_default_arguments() -> None:
    args = gui_shots.build_parser().parse_args([])
    assert args.size == gui_shots.DEFAULT_SIZE
    assert args.lang == "vi"
    assert args.keep is False
    assert args.dark is False


def test_dark_option_is_a_flag() -> None:
    args = gui_shots.build_parser().parse_args(["--lang", "en", "--dark"])
    assert args.dark is True
    assert args.lang == "en"


def test_shot_name_puts_dark_suffix_before_the_extension() -> None:
    assert gui_shots.shot_name("vi", "overview") == "vi-overview.png"
    assert gui_shots.shot_name("vi", "overview", dark=True) == "vi-overview-dark.png"
    assert gui_shots.shot_name("en", "search-preview-word", dark=True) == (
        "en-search-preview-word-dark.png"
    )


def test_expected_names_for_a_light_run() -> None:
    assert gui_shots.expected_names("vi") == EXPECTED_FILES


def test_expected_names_for_a_dark_run() -> None:
    assert gui_shots.expected_names("vi", dark=True) == EXPECTED_DARK_FILES


def test_log_fixture_has_each_level_and_a_traceback_on_the_error() -> None:
    day = date(2026, 12, 18)
    entries = parse_lines(list(gui_shots.log_fixture_lines(day)), day)

    assert [entry.level for entry in entries] == [
        "INFO",
        "INFO",
        "WARNING",
        "INFO",
        "ERROR",
        "WARNING",
    ]
    error = next(entry for entry in entries if entry.level == "ERROR")
    assert error.extra[0] == "Traceback (most recent call last):"


def test_is_blank_true_for_one_colour() -> None:
    assert gui_shots.is_blank(_solid(QColor(200, 30, 30))) is True


@pytest.mark.parametrize(("x", "y"), [(0, 0), (IMAGE_W - 1, IMAGE_H - 1)])
def test_is_blank_false_when_one_pixel_differs(x: int, y: int) -> None:
    image = _solid(QColor(200, 30, 30))
    image.setPixelColor(x, y, QColor(0, 0, 0))
    assert gui_shots.is_blank(image) is False


def test_is_blank_true_for_empty_image() -> None:
    assert gui_shots.is_blank(QImage()) is True


def test_remove_work_retries_until_the_folder_is_gone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work-x"
    (work / "held").mkdir(parents=True)
    calls: list[Path] = []
    real_rmtree = shutil.rmtree

    def locked_once(path: Path, ignore_errors: bool = False) -> None:
        calls.append(path)
        if len(calls) > 1:  # the first attempt finds a file still held open
            real_rmtree(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(shutil, "rmtree", locked_once)
    assert gui_shots.remove_work(work, attempts=3, pause_s=0) is True
    assert not work.exists()
    assert len(calls) == 2


def test_remove_work_reports_a_folder_that_stays(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    work = tmp_path / "work-y"
    work.mkdir()
    monkeypatch.setattr(shutil, "rmtree", lambda path, ignore_errors=False: None)
    assert gui_shots.remove_work(work, attempts=2, pause_s=0) is False
    assert work.exists()


def test_end_to_end_writes_every_screen_and_none_is_blank(tmp_path: Path) -> None:
    out = tmp_path / "shots"
    script = SCRIPTS / "gui_shots.py"
    completed = subprocess.run(
        [
            sys.executable,
            str(script),
            "--out",
            str(out),
            "--size",
            f"{E2E_WIDTH}x{E2E_HEIGHT}",
        ],
        capture_output=True,
        text=True,
        timeout=E2E_TIMEOUT_S,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr
    lines = completed.stdout.splitlines()
    assert "BLANK" not in completed.stdout
    assert sorted(line.split()[1] for line in lines if line.startswith("OK ")) == sorted(
        EXPECTED_FILES
    )
    written = sorted(path.name for path in out.iterdir())
    assert written == sorted(EXPECTED_FILES)
    for name in EXPECTED_FILES:
        image = QImage(str(out / name))
        assert gui_shots.is_blank(image) is False, name
        if name.endswith(TAB_SUFFIXES):
            # The window never gets narrower than its minimum width, so only the height is exact.
            assert image.height() == E2E_HEIGHT, name
            assert image.width() >= E2E_WIDTH, name
