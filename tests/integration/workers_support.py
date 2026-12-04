"""Fake OCR engines for the worker pool tests. Spawned workers import this module by name.

Behaviour is chosen by the engine name and, for hanging engines, by the file name:
- ``fake``: returns a synthetic text at once.
- ``fake-slow``: sleeps a quarter second per page, so a pause can land mid-run.
- ``fake-hang``: a file whose name starts with ``hang-always`` sleeps for a minute on every
  attempt (the pool must time it out). A file whose name starts with ``hang-once`` sleeps once:
  it leaves a marker file beside the (fictional) path and returns text on later attempts.
No engine reads or writes a real document.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path

from docsearch.ocr.base import OcrResult, OcrSettings

HANG_SECONDS = 60.0
SLOW_SECONDS = 0.25
HANG_ALWAYS_PREFIX = "hang-always"
HANG_ONCE_PREFIX = "hang-once"
MARKER_SUFFIX = ".seen"


@dataclass(frozen=True)
class FakeEngine:
    """A synthetic OCR engine with a fixed name and per-page delay."""

    name: str
    delay: float = 0.0
    hangs: bool = False

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        """Return synthetic text for the page, after the configured delay or hang."""
        if self.hangs:
            _maybe_hang(pdf)
        if self.delay > 0:
            time.sleep(self.delay)
        return OcrResult(
            text=f"synthetic page {page_no}",
            mean_confidence=90.0,
            pdf_page_bytes=None,
        )


def _maybe_hang(pdf: Path) -> None:
    if pdf.name.startswith(HANG_ALWAYS_PREFIX):
        time.sleep(HANG_SECONDS)
        return
    if pdf.name.startswith(HANG_ONCE_PREFIX):
        marker = pdf.with_name(pdf.name + MARKER_SUFFIX)
        if not marker.exists():
            marker.write_text("seen", encoding="utf-8")
            time.sleep(HANG_SECONDS)


def fake_engines() -> tuple[FakeEngine, ...]:
    """Engine factory named by the pool's ``engine_source`` in the tests."""
    return (
        FakeEngine(name="fake"),
        FakeEngine(name="fake-slow", delay=SLOW_SECONDS),
        FakeEngine(name="fake-hang", hangs=True),
    )
