"""Tests for the synthetic corpus and fixtures of the screenshot tool (M14-T20)."""

from __future__ import annotations

import sys
import zipfile
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import shot_corpus  # noqa: E402 - the harness lives in ../scripts, not in an importable package
from shot_base import SAMPLE_ARCHIVE_FOLDER, SAMPLE_ARCHIVE_NAME  # noqa: E402

DAY = date(2026, 12, 18)


def test_copy_group_copies_documents_only_and_keeps_the_layout(tmp_path: Path) -> None:
    source = tmp_path / "source"
    (source / "sub").mkdir(parents=True)
    (source / "a.pdf").write_bytes(b"pdf")
    (source / "sub" / "b.docx").write_bytes(b"docx")
    (source / "note.txt").write_text("not a document", encoding="utf-8")
    docs = tmp_path / "docs"
    shot_corpus._copy_group(source, docs, "text")
    copied = sorted(path.relative_to(docs).as_posix() for path in docs.rglob("*") if path.is_file())
    assert copied == ["text/a.pdf", "text/sub/b.docx"]


def test_write_log_fixture_writes_the_lines_of_the_day(tmp_path: Path) -> None:
    path = shot_corpus.write_log_fixture(tmp_path / "logs", DAY)
    assert path.is_file()
    assert path.read_text(encoding="utf-8").splitlines() == list(shot_corpus.log_fixture_lines(DAY))


def test_write_sample_archive_puts_one_zip_in_the_archives_folder(tmp_path: Path) -> None:
    path = shot_corpus.write_sample_archive(tmp_path)
    assert path == tmp_path / SAMPLE_ARCHIVE_FOLDER / SAMPLE_ARCHIVE_NAME
    with zipfile.ZipFile(path) as archive:
        assert archive.namelist() == ["readme.txt"]
