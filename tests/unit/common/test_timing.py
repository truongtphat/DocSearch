"""Tests for the Stopwatch helper."""

from __future__ import annotations

import time

from docsearch.common.timing import Stopwatch


def test_stopwatch_measures() -> None:
    with Stopwatch() as watch:
        time.sleep(0.01)
    assert watch.elapsed >= 0.009


def test_elapsed_is_frozen_after_block() -> None:
    with Stopwatch() as watch:
        time.sleep(0.001)
    first = watch.elapsed
    time.sleep(0.01)
    assert watch.elapsed == first


def test_elapsed_is_zero_before_entering() -> None:
    assert Stopwatch().elapsed == 0.0
