"""Runs the OCR grid over page cases: one OCR call per (page, configuration), then scoring.

The OCR function is injected: ``ocr(config, pdf, page) -> text``. Wall time and the peak
memory of the process tree are taken around that call only; scoring is not timed.
"""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.accuracy.metrics import cer
from docsearch_testkit.ocr_bench.grid import Measurement, OcrConfig, PageCase
from docsearch_testkit.ocr_bench.memory import PeakMemory

OcrFn = Callable[[OcrConfig, Path, int], str]
Progress = Callable[[str], None]


def run_grid(
    cases: Sequence[PageCase],
    configs: Sequence[OcrConfig],
    ocr: OcrFn,
    progress: Progress | None = None,
) -> list[Measurement]:
    """Measure every configuration on every page; configurations are the outer loop."""
    results: list[Measurement] = []
    for number, config in enumerate(configs, start=1):
        if progress is not None:
            progress(f"config {number}/{len(configs)}: {config.label}")
        results.extend(measure_page(case, config, ocr) for case in cases)
    return results


def measure_page(case: PageCase, config: OcrConfig, ocr: OcrFn) -> Measurement:
    """OCR one page once and score the text against the page's truth.

    An OCR error is not caught here: it stops the run, so a failed page can never make a
    configuration look better than it is.
    """
    with PeakMemory() as memory:
        started = time.perf_counter()
        text = ocr(config, case.pdf, case.page)
        seconds = time.perf_counter() - started
    return Measurement(
        profile=case.set_name,
        config=config,
        cer=cer(case.truth, text),
        cer_no_accent=cer(case.truth, text, ignore_accents=True),
        seconds=seconds,
        peak_mb=memory.peak_delta_mb,
    )
