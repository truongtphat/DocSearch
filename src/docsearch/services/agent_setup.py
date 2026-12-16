"""The launch command for the MCP server and the setup snippets for three kinds of agent app.

Shared by the CLI (``docsearch mcp config``) and the desktop app (AI agents settings), so the
snippets exist once (M12-T04, M12-T05, D-088). No files are read or written here except
``running_launch_command`` asks the running program where it lives. No Typer or Qt import.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from docsearch.common.paths import cli_program, is_frozen

SERVER_ARGS: Final[tuple[str, ...]] = ("mcp", "serve")
_MODULE_ARGS: Final[tuple[str, ...]] = ("-m", "docsearch")
_SERVER_NAME: Final = "docsearch"
_CLAUDE_DESKTOP_HEADING: Final = "Claude Desktop (claude_desktop_config.json):"
_CLAUDE_CODE_HEADING: Final = "Claude Code (run in a terminal):"
_OTHER_HEADING: Final = "Other MCP clients:"


@dataclass(frozen=True, slots=True)
class LaunchCommand:
    """The program and arguments that start ``docsearch mcp serve`` on stdin and stdout."""

    command: str
    args: tuple[str, ...]


def _script_name() -> str:
    return "docsearch.exe" if os.name == "nt" else "docsearch"


def running_launch_command(config: Path | None) -> LaunchCommand:
    """The launch command of the program that is running now, with ``--config`` when given.

    ``config`` must already be absolute. Reads the running program's location only.
    """
    frozen = is_frozen()
    executable = cli_program() if frozen else Path(sys.executable)
    return launch_command(
        frozen=frozen,
        executable=executable,
        scripts_dir=Path(sys.executable).parent,
        config=config,
    )


def launch_command(
    *, frozen: bool, executable: Path, scripts_dir: Path, config: Path | None = None
) -> LaunchCommand:
    """Pick the program that serves MCP, in this order: packaged CLI, venv script, ``python -m``.

    ``config`` (an absolute path) is put before the subcommand, as the root option must be.
    """
    if frozen:
        cmd = LaunchCommand(str(executable), SERVER_ARGS)
    else:
        script = scripts_dir / _script_name()
        if script.is_file():
            cmd = LaunchCommand(str(script), SERVER_ARGS)
        else:
            cmd = LaunchCommand(str(executable), (*_MODULE_ARGS, *SERVER_ARGS))
    if config is None:
        return cmd
    return LaunchCommand(cmd.command, _with_config(cmd.args, config))


def _with_config(args: tuple[str, ...], config: Path) -> tuple[str, ...]:
    """Insert ``--config <path>`` before the ``mcp serve`` words (the last two)."""
    head, tail = args[: -len(SERVER_ARGS)], args[-len(SERVER_ARGS) :]
    return (*head, "--config", str(config), *tail)


def desktop_dict(cmd: LaunchCommand) -> dict[str, object]:
    """The ``claude_desktop_config.json`` entry as a dict."""
    entry: dict[str, object] = {"command": cmd.command, "args": list(cmd.args)}
    return {"mcpServers": {_SERVER_NAME: entry}}


def desktop_snippet(cmd: LaunchCommand) -> str:
    """The Claude Desktop settings snippet as indented JSON."""
    return json.dumps(desktop_dict(cmd), indent=2, ensure_ascii=False)


def _shell_word(word: str, *, always: bool) -> str:
    if always or any(char.isspace() for char in word):
        return f'"{word}"'
    return word


def code_snippet(cmd: LaunchCommand) -> str:
    """The one-line ``claude mcp add`` command for Claude Code."""
    words = [_shell_word(cmd.command, always=True)]
    words += [_shell_word(arg, always=False) for arg in cmd.args]
    return f"claude mcp add {_SERVER_NAME} -- " + " ".join(words)


def generic_dict(cmd: LaunchCommand) -> dict[str, object]:
    """The generic stdio entry as a dict."""
    return {"command": cmd.command, "args": list(cmd.args), "transport": "stdio"}


def generic_snippet(cmd: LaunchCommand) -> str:
    """The generic stdio entry for any other MCP client, as indented JSON."""
    return json.dumps(generic_dict(cmd), indent=2, ensure_ascii=False)


def text_sections(cmd: LaunchCommand, choice: str) -> list[str]:
    """The printed blocks for ``choice`` (``desktop``, ``code``, ``generic`` or ``all``)."""
    sections: list[str] = []
    if choice in ("desktop", "all"):
        sections.append(f"{_CLAUDE_DESKTOP_HEADING}\n{desktop_snippet(cmd)}\n")
    if choice in ("code", "all"):
        sections.append(f"{_CLAUDE_CODE_HEADING}\n{code_snippet(cmd)}\n")
    if choice in ("generic", "all"):
        sections.append(f"{_OTHER_HEADING}\n{generic_snippet(cmd)}\n")
    return sections
