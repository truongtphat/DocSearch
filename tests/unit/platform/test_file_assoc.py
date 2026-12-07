"""The default PDF program from the file association (M9-T13, D-074).

The association query is a fake; the registry is never read.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.platform.file_assoc import default_program


def test_quoted_program_path_is_returned_when_the_file_exists(tmp_path: Path) -> None:
    exe = tmp_path / "Apps" / "chrome.exe"
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"")
    queried: list[str] = []

    def query(extension: str) -> str:
        queried.append(extension)
        return f'"{exe}"'

    found = default_program(".pdf", query=query)

    assert found == exe
    assert queried == [".pdf"]


def test_program_path_that_does_not_exist_gives_none(tmp_path: Path) -> None:
    missing = tmp_path / "Gone" / "msedge.exe"

    found = default_program(".pdf", query=lambda _: f'"{missing}"')

    assert found is None


def test_no_registered_program_gives_none() -> None:
    found = default_program(".pdf", query=lambda _: None)

    assert found is None


def test_empty_answer_gives_none() -> None:
    found = default_program(".pdf", query=lambda _: "")

    assert found is None
