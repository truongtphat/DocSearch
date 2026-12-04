"""Explorer selection and printing of the platform opener (M5-T05).

Only argument lists are built and fake callables are called. No Explorer window opens and no
document is printed.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import pytest

from docsearch.platform.opener import (
    EXPLORER,
    PrintUnavailableError,
    WindowsOpener,
    explorer_select_argv,
)


class Recorder:
    """Collects the process starts and shell calls the opener makes."""

    def __init__(self) -> None:
        self.argv: list[list[str]] = []
        self.printed: list[str] = []

    def run(self, argv: Sequence[str]) -> None:
        self.argv.append(list(argv))

    def start_file(self, path: str) -> None:
        del path

    def print_file(self, path: str) -> None:
        self.printed.append(path)


def _opener(recorder: Recorder, *, printing: bool = True) -> WindowsOpener:
    return WindowsOpener(
        run=recorder.run,
        start_file=recorder.start_file,
        find_viewer=lambda: None,
        start_print=recorder.print_file if printing else None,
    )


@pytest.mark.windows
def test_explorer_argument_quotes_a_path_with_spaces_and_diacritics() -> None:
    target = Path("D:/Ho so") / "Hợp đồng thuê nhà.pdf"

    argv = explorer_select_argv(target)

    assert argv == [EXPLORER, f'/select,"{target}"']


@pytest.mark.windows
def test_reveal_passes_the_quoted_argument_as_a_list() -> None:
    recorder = Recorder()
    target = Path("D:/Ho so") / "Bao cao 2026.docx"

    _opener(recorder).reveal(target)

    assert recorder.argv == [[EXPLORER, f'/select,"{target}"']]


def test_print_file_uses_the_print_shell_call() -> None:
    recorder = Recorder()
    target = Path("D:/Ho so") / "Hop dong.pdf"

    _opener(recorder).print_file(target)

    assert recorder.printed == [str(target)]
    assert recorder.argv == []


def test_print_without_a_print_shell_raises_a_clear_error() -> None:
    recorder = Recorder()

    with pytest.raises(PrintUnavailableError):
        _opener(recorder, printing=False).print_file(Path("D:/Ho so") / "a.pdf")

    assert recorder.printed == []
