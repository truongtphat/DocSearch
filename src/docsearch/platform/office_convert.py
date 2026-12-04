"""Shared helpers for office converters that run a child program (M4-T02, M4-T03).

``ConversionError`` is raised by every converter (Word and LibreOffice). The helpers start a
program without a shell and with a timeout, and list and stop processes by image name, so
``word_com`` and ``libreoffice`` only add their own command lines. Messages never contain
document text.
"""

from __future__ import annotations

import csv
import io
import subprocess
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError

LIST_TIMEOUT = (
    10.0  # for tasklist and taskkill, so a short conversion timeout cannot disable cleanup
)
_CREATE_NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class ConversionError(DocSearchError):
    """A converter could not convert the file: not started, timed out, failed or wrote nothing."""


Runner = Callable[[Sequence[str], float], subprocess.CompletedProcess[bytes]]


def run_process(argv: Sequence[str], timeout: float) -> subprocess.CompletedProcess[bytes]:
    """Run a program without a shell and with a timeout; raises ``TimeoutExpired``."""
    return subprocess.run(
        list(argv),
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=timeout,
        check=False,
        shell=False,
        creationflags=_CREATE_NO_WINDOW,
    )


def call_process(
    run: Runner,
    argv: list[str],
    timeout: float,
    what: str,
    *,
    path: Path | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run one program through the runner; timeouts and start failures become errors."""
    try:
        return run(argv, timeout)
    except subprocess.TimeoutExpired as exc:
        raise ConversionError(f"{what} timed out", path=path) from exc
    except OSError as exc:
        raise ConversionError(f"{what} could not be started", path=path) from exc


def parse_pids(listing: bytes, image: str) -> frozenset[int]:
    """PIDs of ``image`` rows in ``tasklist /FO CSV /NH`` output."""
    pids: set[int] = set()
    for row in csv.reader(io.StringIO(listing.decode("utf-8", errors="replace"))):
        if len(row) >= 2 and row[0].casefold() == image.casefold() and row[1].isdigit():
            pids.add(int(row[1]))
    return frozenset(pids)


def running_pids(run: Runner, image: str, what: str) -> frozenset[int]:
    """PIDs of running processes named ``image``. Raises if the list cannot be read."""
    argv = ["tasklist", "/FI", f"IMAGENAME eq {image}", "/FO", "CSV", "/NH"]
    completed = call_process(run, argv, LIST_TIMEOUT, f"{what} process listing")
    if completed.returncode != 0:
        raise ConversionError(f"{what} processes could not be listed")
    return parse_pids(completed.stdout, image)


def stop_pids(run: Runner, pids: Iterable[int], what: str) -> None:
    """Kill each process and its child processes. Only the PIDs given are touched."""
    for pid in sorted(pids):
        call_process(run, ["taskkill", "/PID", str(pid), "/T", "/F"], LIST_TIMEOUT, f"{what} stop")
