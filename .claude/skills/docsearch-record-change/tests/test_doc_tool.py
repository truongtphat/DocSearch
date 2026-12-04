"""Tests for doc_tool.py on fictional decisions and changelog files."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import doc_tool

DECISIONS_TEXT = "# Decisions\n\n## D-001 · First\n- fact one\n\n## D-002 · Second\n- fact two ✓\n"
CHANGELOG_TEXT = (
    "# Changelog\n\nFormat note.\n\n---\n\n"
    "## 2026-01-02 · Newer\n- a\n\n## 2026-01-01 · Older\n- b\n"
)


def make_repo(tmp_path: Path, newline: str = "\n") -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "CLAUDE.md").write_text("x", encoding="utf-8")
    for name, text in (("decisions.md", DECISIONS_TEXT), ("changelog.md", CHANGELOG_TEXT)):
        (tmp_path / "docs" / name).write_bytes(text.replace("\n", newline).encode("utf-8"))
    return tmp_path


def entry(tmp_path: Path, text: str) -> Path:
    path = tmp_path / "entry.md"
    path.write_bytes(text.encode("utf-8"))
    return path


def test_decision_is_appended_with_unicode(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    doc_tool.add_decision(root, entry(tmp_path, "## D-003 · Third → fine\n- fact ✓\n"))
    text = (root / "docs" / "decisions.md").read_text(encoding="utf-8")
    assert text.startswith(DECISIONS_TEXT.rstrip("\n"))
    assert text.endswith("## D-003 · Third → fine\n- fact ✓\n")


def test_decision_with_wrong_number_is_rejected_and_file_untouched(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    before = (root / "docs" / "decisions.md").read_bytes()
    with pytest.raises(doc_tool.DocToolError, match="D-003"):
        doc_tool.add_decision(root, entry(tmp_path, "## D-007 · Skip\n- x\n"))
    assert (root / "docs" / "decisions.md").read_bytes() == before


def test_decision_without_heading_is_rejected(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    with pytest.raises(doc_tool.DocToolError, match="must start"):
        doc_tool.add_decision(root, entry(tmp_path, "just text\n"))


def test_crlf_endings_are_preserved(tmp_path: Path) -> None:
    root = make_repo(tmp_path, newline="\r\n")
    doc_tool.add_decision(root, entry(tmp_path, "## D-003 · Third\n- x\n"))
    raw = (root / "docs" / "decisions.md").read_bytes()
    assert b"\r\n" in raw
    assert b"\n" not in raw.replace(b"\r\n", b"")


def test_changelog_entry_goes_above_the_newest(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    doc_tool.add_changelog(root, entry(tmp_path, "## 2026-01-03 · Newest\n- c ✓\n"))
    text = (root / "docs" / "changelog.md").read_text(encoding="utf-8")
    assert text.index("Newest") < text.index("Newer") < text.index("Older")
    assert text.index("Format note.") < text.index("Newest")


def test_changelog_without_separator_is_rejected(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    (root / "docs" / "changelog.md").write_text("# Changelog\n", encoding="utf-8")
    with pytest.raises(doc_tool.DocToolError, match="separator"):
        doc_tool.add_changelog(root, entry(tmp_path, "## 2026-01-03 · X\n- c\n"))


def test_empty_entry_is_rejected(tmp_path: Path) -> None:
    root = make_repo(tmp_path)
    with pytest.raises(doc_tool.DocToolError, match="empty"):
        doc_tool.add_changelog(root, entry(tmp_path, "\n\n"))


def test_write_refuses_to_shrink(tmp_path: Path) -> None:
    target = tmp_path / "f.md"
    target.write_text("hello world", encoding="utf-8")
    with pytest.raises(doc_tool.DocToolError, match="shrink"):
        doc_tool.write_atomic(target, "hi", "\n", old_size=11)
    assert target.read_text(encoding="utf-8") == "hello world"
    assert list(tmp_path.glob("*.tmp")) == []


def test_main_reports_errors_with_exit_code_1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_repo(tmp_path)
    code = doc_tool.main(
        ["decision", "--file", str(entry(tmp_path, "oops\n")), "--root", str(root)]
    )
    assert code == 1
    assert "ERROR" in capsys.readouterr().err


def test_main_success_prints_the_heading(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = make_repo(tmp_path)
    code = doc_tool.main(
        [
            "changelog",
            "--file",
            str(entry(tmp_path, "## 2026-02-01 · Added\n- z\n")),
            "--root",
            str(root),
        ]
    )
    assert code == 0
    assert "2026-02-01 · Added" in capsys.readouterr().out
