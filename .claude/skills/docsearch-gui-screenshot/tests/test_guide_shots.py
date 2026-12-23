"""Tests for the user-guide picture tool."""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import guide_shots  # noqa: E402 - the harness lives in ../scripts, not in a package

pytestmark = pytest.mark.gui


def test_the_names_are_the_ones_the_guides_link_to() -> None:
    docs = Path(__file__).resolve().parents[4] / "docs"
    for lang, guide in (("vi", "user-guide.vi.md"), ("en", "user-guide.md")):
        text = (docs / guide).read_text(encoding="utf-8")
        for screen in ("search", "overview", "invoices", "log"):
            assert f"img/gui/{guide_shots.file_name(screen, lang)})" in text


def test_the_extra_files_are_invoices_with_a_pdf_copy_and_one_damaged_file(tmp_path: Path) -> None:
    (tmp_path / guide_shots.DAMAGED_FILE).parent.mkdir()
    guide_shots.add_guide_files(tmp_path)
    folder = tmp_path / guide_shots.INVOICE_FOLDER
    xml = {p.stem for p in folder.glob("*.xml")}
    assert len(xml) == 13
    assert {p.stem for p in folder.glob("*.pdf")} == xml
    assert (tmp_path / guide_shots.DAMAGED_FILE).is_file()


def test_end_to_end_writes_the_four_pictures_and_cleans_up(
    tmp_path: Path, run_tool: Callable[..., subprocess.CompletedProcess[str]]
) -> None:
    out, work = tmp_path / "out", tmp_path / "work"

    args = ("--out", str(out), "--lang", "en", "--work-parent", str(work))
    done = run_tool("guide_shots.py", *args)

    assert done.returncode == 0, done.stderr
    assert {p.name for p in out.iterdir()} == {
        f"guide-{screen}-en.png" for screen in ("search", "overview", "invoices", "log")
    }
    assert list(work.iterdir()) == []
