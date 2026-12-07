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
    explorer_select_command,
)


class Recorder:
    """Collects the process starts and shell calls the opener makes."""

    def __init__(self) -> None:
        self.argv: list[list[str]] = []
        self.printed: list[str] = []
        self.commands: list[str] = []

    def run(self, argv: Sequence[str]) -> None:
        self.argv.append(list(argv))

    def start_file(self, path: str) -> None:
        del path

    def start_command(self, command: str) -> None:
        self.commands.append(command)

    def print_file(self, path: str) -> None:
        self.printed.append(path)


def _opener(recorder: Recorder, *, printing: bool = True) -> WindowsOpener:
    return WindowsOpener(
        run=recorder.run,
        start_file=recorder.start_file,
        find_viewer=lambda: None,
        find_default_pdf=lambda: None,
        start_command=recorder.start_command,
        start_print=recorder.print_file if printing else None,
    )


@pytest.mark.windows
def test_explorer_command_quotes_only_the_path() -> None:
    # Explorer does not read C runtime quoting: the whole "/select,..." in quotes or an
    # escaped \" makes it open Documents. Only the path may be quoted.
    target = Path("D:/Ho so, 2026") / "Hợp đồng thuê nhà.pdf"

    command = explorer_select_command(target)

    assert command == f'{EXPLORER} /select,"{target}"'
    assert '\\"' not in command


@pytest.mark.windows
def test_reveal_starts_the_command_line_as_one_string() -> None:
    recorder = Recorder()
    target = Path("D:/Ho so") / "Bao cao 2026.docx"

    _opener(recorder).reveal(target)

    assert recorder.commands == [f'{EXPLORER} /select,"{target}"']
    assert recorder.argv == []


@pytest.mark.windows
def test_a_relative_path_is_made_absolute() -> None:
    recorder = Recorder()

    _opener(recorder).show_in_folder(Path("x.pdf"))

    assert recorder.commands == [f'{EXPLORER} /select,"{Path("x.pdf").absolute()}"']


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
