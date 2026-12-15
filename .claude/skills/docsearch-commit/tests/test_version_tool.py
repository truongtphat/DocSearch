"""Tests for version_tool.py on temporary folders with the three version files.

No test touches the real repository; see tests/test_version_sync.py for the real check.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import commit_tool
import version_tool

PYPROJECT_LF = (
    "[build-system]\n"
    'requires = ["hatchling>=1.25"]\n\n'
    "[project]\n"
    'name = "docsearch"\n'
    'version = "0.1.0"\n'
    'description = "Fake"\n\n'
    "[tool.other]\n"
    'version = "9.9.9"\n'
)
INIT_LF = '"""Fake package."""\n\n__version__ = "0.1.0"\n'
ISS_LF = '[Setup]\n#define MyAppVersion "0.1.0"\nAppVersion={#MyAppVersion}\n'


def write_set(root: Path, pyproject: str = PYPROJECT_LF, iss: str = ISS_LF) -> None:
    files = {
        "pyproject.toml": pyproject,
        "src/docsearch/__init__.py": INIT_LF,
        "build/installer.iss": iss,
    }
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))


def write_version(root: Path, rel: str, version: str) -> None:
    path = root / rel
    text = path.read_bytes().decode("utf-8")
    path.write_bytes(text.replace("0.1.0", version, 1).encode("utf-8"))


@pytest.fixture
def root(tmp_path: Path) -> Path:
    write_set(tmp_path)
    return tmp_path


def test_show_prints_the_version(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert version_tool.main(["--root", str(root), "show"]) == 0
    assert capsys.readouterr().out == "0.1.0\n"


def test_check_ok(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert version_tool.main(["--root", str(root), "check"]) == 0
    assert capsys.readouterr().out == "OK version 0.1.0\n"


def test_check_mismatch_names_both_values(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_version(root, "src/docsearch/__init__.py", "0.2.0")
    assert version_tool.main(["--root", str(root), "check"]) == 1
    out = capsys.readouterr().out
    assert out.startswith("FAIL")
    assert "pyproject.toml 0.1.0" in out
    assert "src/docsearch/__init__.py 0.2.0" in out
    assert "build/installer.iss 0.1.0" in out


def test_bad_form_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_set(tmp_path, pyproject=PYPROJECT_LF.replace('"0.1.0"', '"0.1"', 1))
    write_version(tmp_path, "src/docsearch/__init__.py", "0.1")
    write_version(tmp_path, "build/installer.iss", "0.1")
    assert version_tool.main(["--root", str(tmp_path), "check"]) == 1
    assert "pyproject.toml 0.1" in capsys.readouterr().out


def test_missing_file_fails_naming_it(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (root / "build" / "installer.iss").unlink()
    assert version_tool.main(["--root", str(root), "check"]) == 1
    assert "build/installer.iss: file not found" in capsys.readouterr().out


def test_no_match_fails_naming_the_file(tmp_path: Path) -> None:
    write_set(tmp_path, iss="[Setup]\nAppName=Fake\n")
    with pytest.raises(
        version_tool.VersionError, match=re.escape("build/installer.iss: expected one")
    ):
        version_tool.read_versions(tmp_path)


def test_two_matches_fail(tmp_path: Path) -> None:
    write_set(tmp_path)
    path = tmp_path / "src" / "docsearch" / "__init__.py"
    path.write_bytes((INIT_LF + '__version__ = "0.1.0"\n').encode("utf-8"))
    with pytest.raises(
        version_tool.VersionError, match=re.escape("src/docsearch/__init__.py: expected one")
    ):
        version_tool.read_versions(tmp_path)


@pytest.mark.parametrize(
    ("version", "part", "expected"),
    [
        ("0.1.0", "patch", "0.1.1"),
        ("0.1.0", "minor", "0.2.0"),
        ("0.1.9", "minor", "0.2.0"),
        ("0.2.3", "major", "1.0.0"),
        ("1.2.3", "minor", "1.3.0"),
        ("1.2.3", "major", "2.0.0"),
        ("1.2.3", "patch", "1.2.4"),
    ],
)
def test_next_version(version: str, part: str, expected: str) -> None:
    assert version_tool.next_version(version, part) == expected


@pytest.mark.parametrize("version", ["0.1", "0.1.0.1", "01.2.3", "v0.1.0", "0.1.0\n"])
def test_next_version_rejects_bad_form(version: str) -> None:
    with pytest.raises(version_tool.VersionError):
        version_tool.next_version(version, "patch")


def test_bump_changes_only_the_version_line(tmp_path: Path) -> None:
    crlf_iss = ISS_LF.replace("\n", "\r\n")
    write_set(tmp_path, iss=crlf_iss)
    before = {rel: (tmp_path / rel).read_bytes() for rel in version_tool.VERSION_PATHS}
    assert version_tool.bump(tmp_path, "minor") == ("0.1.0", "0.2.0")
    assert (tmp_path / "pyproject.toml").read_bytes() == before["pyproject.toml"].replace(
        b'version = "0.1.0"', b'version = "0.2.0"', 1
    )
    init_after = (tmp_path / "src" / "docsearch" / "__init__.py").read_bytes()
    assert init_after == before["src/docsearch/__init__.py"].replace(b'"0.1.0"', b'"0.2.0"', 1)
    iss_after = (tmp_path / "build" / "installer.iss").read_bytes()
    assert iss_after == before["build/installer.iss"].replace(b'"0.1.0"', b'"0.2.0"', 1)
    assert b"\r\n" in iss_after and b"\r\r\n" not in iss_after
    assert version_tool.current_version(tmp_path) == "0.2.0"


def test_bump_keeps_crlf_pyproject(tmp_path: Path) -> None:
    write_set(tmp_path, pyproject=PYPROJECT_LF.replace("\n", "\r\n"))
    assert version_tool.bump(tmp_path, "patch") == ("0.1.0", "0.1.1")
    text = (tmp_path / "pyproject.toml").read_bytes()
    assert text.count(b"\r\n") == PYPROJECT_LF.count("\n")
    assert b'version = "0.1.1"\r\n' in text
    assert b'version = "9.9.9"\r\n' in text


def test_major_bump_resets_minor_and_patch(tmp_path: Path) -> None:
    write_set(tmp_path)
    write_version(tmp_path, "src/docsearch/__init__.py", "0.1.0")
    assert version_tool.bump(tmp_path, "major") == ("0.1.0", "1.0.0")
    assert version_tool.current_version(tmp_path) == "1.0.0"


def test_pyproject_version_outside_project_table_is_untouched(tmp_path: Path) -> None:
    write_set(tmp_path)
    version_tool.bump(tmp_path, "minor")
    assert b'[tool.other]\nversion = "9.9.9"\n' in (tmp_path / "pyproject.toml").read_bytes()


def test_pyproject_version_before_project_table_is_not_matched(tmp_path: Path) -> None:
    text = 'version = "7.7.7"\n\n' + PYPROJECT_LF
    write_set(tmp_path, pyproject=text)
    assert version_tool.read_versions(tmp_path)["pyproject.toml"] == "0.1.0"


def test_dry_run_writes_nothing(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    before = (root / "pyproject.toml").read_bytes()
    assert version_tool.main(["--root", str(root), "bump", "minor", "--dry-run"]) == 0
    assert capsys.readouterr().out == "0.1.0 -> 0.2.0\n"
    assert (root / "pyproject.toml").read_bytes() == before
    assert version_tool.current_version(root) == "0.1.0"


def test_bump_cli_prints_old_and_new(root: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert version_tool.main(["--root", str(root), "bump", "patch"]) == 0
    assert capsys.readouterr().out == "0.1.0 -> 0.1.1\n"
    assert version_tool.current_version(root) == "0.1.1"


def test_bump_with_inconsistent_versions_writes_nothing(root: Path) -> None:
    write_version(root, "build/installer.iss", "0.3.0")
    before = (root / "pyproject.toml").read_bytes()
    with pytest.raises(version_tool.VersionError):
        version_tool.bump(root, "patch")
    assert (root / "pyproject.toml").read_bytes() == before


def test_bump_cli_bad_part_is_usage_error(root: Path) -> None:
    assert version_tool.main(["--root", str(root), "bump", "huge"]) == 2
    assert version_tool.current_version(root) == "0.1.0"


def test_missing_file_exit_1_on_bump(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_set(tmp_path)
    (tmp_path / "pyproject.toml").unlink()
    assert version_tool.main(["--root", str(tmp_path), "bump", "patch"]) == 1
    assert "pyproject.toml: file not found" in capsys.readouterr().out


@pytest.mark.parametrize("commit_type", commit_tool.COMMIT_TYPES)
def test_part_for_type(commit_type: str) -> None:
    expected = {"feat": "minor", "fix": "patch"}.get(commit_type)
    assert version_tool.part_for_type(commit_type) == expected
