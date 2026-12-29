"""Run times of the test files, used by ``parallel_check.py`` to balance its chunks.

A library, not a command. The store is one git-ignored JSON file with test paths and milliseconds.
Stdlib only.
"""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from collections.abc import Mapping, Sequence
from pathlib import Path


def read_times(store: Path, kind: str) -> dict[str, dict[str, int]]:
    """Milliseconds per step and file. ``kind``: ``used`` (the last run was cut with these, so
    ``--only`` finds the same parts) or ``measured``. Empty when there are none."""
    try:
        return dict(json.loads(store.read_text(encoding="utf-8"))[kind])
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def save_times(
    store: Path,
    used: Mapping[str, Mapping[str, int]],
    measured: Mapping[str, Mapping[str, int]],
) -> None:
    """Keep the times for the next run."""
    store.parent.mkdir(exist_ok=True)
    text = json.dumps({"used": used, "measured": measured}, indent=0, sort_keys=True)
    store.write_text(text, encoding="utf-8")


def weigh(files: Sequence[tuple[str, int]], times: Mapping[str, int]) -> list[tuple[str, int]]:
    """``(path, milliseconds)``: measured, or estimated from the size for an unknown file."""
    known = [(size, times[path]) for path, size in files if path in times]
    rate = sum(ms for _size, ms in known) / (sum(size for size, _ms in known) or 1) or 1.0
    return [(path, times.get(path, round(size * rate)) + 1) for path, size in files]


def file_times(report: str) -> dict[str, int]:
    """Milliseconds per test file (fixtures included) from a pytest JUnit report."""
    times: dict[str, int] = {}
    for case in ET.fromstring(report).iter("testcase"):
        path = case.get("file", "").replace("\\", "/")
        times[path] = times.get(path, 0) + round(float(case.get("time", "0")) * 1000)
    return times
