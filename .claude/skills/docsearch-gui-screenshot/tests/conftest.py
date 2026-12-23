"""Runs a picture tool in a process of its own.

A tool opens the real app with the real fonts and theme. In the test process its window, style
and timers would stay behind, and later tests would see them.
"""

from __future__ import annotations

import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
ENV_TESSDATA = "TESSDATA_PREFIX"
TIMEOUT_S = 300

RunTool = Callable[..., "subprocess.CompletedProcess[str]"]


@pytest.fixture
def run_tool() -> RunTool:
    """Run ``scripts/<name>`` without OCR: the archive is then built without its scanned file."""

    def run(name: str, *args: str) -> subprocess.CompletedProcess[str]:
        env = {key: value for key, value in os.environ.items() if key != ENV_TESSDATA}
        return subprocess.run(
            [sys.executable, str(SCRIPTS / name), *args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            timeout=TIMEOUT_S,
            check=False,
        )

    return run
