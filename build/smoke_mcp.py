"""Smoke check of the MCP server in a program (M12-T10, D-088). Not shipped.

Usage (run with the project venv or with plain ``py -3``; stdlib only):

- ``python build/smoke_mcp.py <docsearch-cli.exe> <empty data folder>`` runs the packaged program;
- ``python build/smoke_mcp.py --python-module <python.exe> <empty data folder>`` runs the dev
  program as ``python -m docsearch``.

The program runs ``mcp serve``. One legacy ``initialize`` line is written to its stdin, then stdin
is closed. Within 30 s the program must exit 0 and print exactly one stdout line: a JSON-RPC 2.0
reply whose ``result.serverInfo.name`` is ``DocSearch``. ``DOCSEARCH_DATA_DIR`` and
``LOCALAPPDATA`` both point at the data folder, so real app data is never touched.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Final

TIMEOUT_SECONDS: Final = 30
SERVER_NAME: Final = "DocSearch"
USAGE: Final = (
    "usage: smoke_mcp.py <docsearch-cli.exe> <empty data folder>\n"
    "       smoke_mcp.py --python-module <python.exe> <empty data folder>\n"
)
_PACKAGED_ENV_DROP: Final = ("PYTHONHOME", "PYTHONPATH")


def initialize_line() -> bytes:
    """One legacy (2025-11-25) ``initialize`` request as a newline-ended UTF-8 line."""
    request: dict[str, object] = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-11-25",
            "capabilities": {},
            "clientInfo": {"name": "smoke", "version": "1"},
        },
    }
    return (json.dumps(request) + "\n").encode("utf-8")


def check_reply(stdout: bytes) -> str | None:
    """None when ``stdout`` is exactly one good JSON-RPC reply; otherwise the reason."""
    lines = stdout.splitlines()
    if len(lines) != 1:
        return f"expected one line on stdout, got {len(lines)}"
    try:
        reply: object = json.loads(lines[0].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return "stdout is not JSON"
    if not isinstance(reply, dict) or reply.get("jsonrpc") != "2.0":
        return "the reply is not JSON-RPC 2.0"
    if "error" in reply:
        return "the server replied with an error"
    result = reply.get("result")
    server = result.get("serverInfo") if isinstance(result, dict) else None
    name = server.get("name") if isinstance(server, dict) else None
    if name != SERVER_NAME:
        return "serverInfo.name is not DocSearch"
    return None


def server_command(argv: list[str]) -> tuple[list[str], bool] | None:
    """The command that starts ``mcp serve`` and whether it is a packaged program, or None."""
    if argv[:1] == ["--python-module"]:
        if len(argv) != 3:
            return None
        return [argv[1], "-m", "docsearch", "mcp", "serve"], False
    if len(argv) != 2:
        return None
    return [argv[0], "mcp", "serve"], True


def prepare_data_folder(folder: Path) -> str | None:
    """Create the empty data folder. None when it is ready; otherwise the reason."""
    if folder.exists() and not folder.is_dir():
        return "the data folder path is not a folder"
    if folder.is_dir() and any(folder.iterdir()):
        return "the data folder is not empty"
    folder.mkdir(parents=True, exist_ok=True)
    return None


def server_environment(folder: Path, packaged: bool) -> dict[str, str]:
    """The environment with both data variables on the temp folder. A packaged program runs
    with no Python variables and no venv on PATH, as on a PC without Python (as build.ps1 does)."""
    env = dict(os.environ)
    env["DOCSEARCH_DATA_DIR"] = str(folder)
    env["LOCALAPPDATA"] = str(folder)
    if packaged:
        for key in _PACKAGED_ENV_DROP:
            env.pop(key, None)
        env["PATH"] = os.pathsep.join(
            part for part in env.get("PATH", "").split(os.pathsep) if ".venv" not in part
        )
    return env


def run_server(command: list[str], env: dict[str, str]) -> str | None:
    """Run the server with the initialize line. None when it passed; otherwise the reason."""
    try:
        completed = subprocess.run(
            command,
            input=initialize_line(),
            capture_output=True,
            env=env,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return f"did not exit within {TIMEOUT_SECONDS} s"
    except OSError:
        return "the program could not be started"
    if completed.returncode != 0:
        return f"exit code {completed.returncode}"
    return check_reply(completed.stdout)


def main(argv: list[str]) -> int:
    """Entry point. Exit 0 with ``MCP SMOKE OK``; 1 with one reason line; 2 on a usage error."""
    parsed = server_command(argv)
    if parsed is None:
        sys.stderr.write(USAGE)
        return 2
    command, packaged = parsed
    folder = Path(argv[-1])
    reason = prepare_data_folder(folder) or run_server(
        command, server_environment(folder, packaged)
    )
    if reason is None:
        print("MCP SMOKE OK")
        return 0
    print(f"MCP SMOKE FAILED: {reason}")
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
