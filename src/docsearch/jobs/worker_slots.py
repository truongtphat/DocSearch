"""The worker processes of the OCR pool: spawn, time out stuck pages, replace exited workers.

:class:`WorkerSlots` owns one :class:`Slot` per worker position. Each slot's process is
replaced when it exits (after ``max_pages``, after a timeout kill, or after a crash); a slot
whose worker crashed :data:`MAX_CRASHES_IN_ROW` times in a row is left empty, and both the
crash and the giving up are logged. Split out of ``workers.py``; behaviour is unchanged.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from ctypes import c_double
from dataclasses import dataclass, replace
from multiprocessing.context import SpawnContext, SpawnProcess
from multiprocessing.queues import Queue as ResultQueue
from multiprocessing.sharedctypes import SynchronizedArray

from docsearch.domain.models import OcrJob
from docsearch.jobs.queue import OcrJobQueue
from docsearch.jobs.worker_proc import (
    SLOT_FIELDS,
    OcrPageResult,
    WorkerSpec,
    fail_quietly,
    read_fields,
    worker_main,
    write_fields,
)

MAX_CRASHES_IN_ROW = 3
JOIN_SECONDS = 5.0
TIMEOUT_CODE = "timeout"

log = logging.getLogger("docsearch.ocr")


@dataclass
class Slot:
    """One worker position in the pool; its process is replaced when it exits."""

    index: int
    state: SynchronizedArray[c_double]
    generation: int = 0
    process: SpawnProcess | None = None
    crashes_in_row: int = 0
    killed_for_timeout: bool = False


class WorkerSlots:
    """The worker processes of one pool.

    ``template`` is the spec every worker gets; only its ``worker_id`` changes per spawn.
    """

    def __init__(
        self,
        ctx: SpawnContext,
        results: ResultQueue[OcrPageResult],
        template: WorkerSpec,
        page_timeout: float,
    ) -> None:
        self._ctx = ctx
        self._results = results
        self._template = template
        self._page_timeout = page_timeout
        self._slots: list[Slot] = []

    def start(self, count: int) -> None:
        """Make ``count`` fresh slots and start a worker in each."""
        self._slots = [
            Slot(index, self._ctx.Array("d", SLOT_FIELDS, lock=True)) for index in range(count)
        ]
        for slot in self._slots:
            self._spawn(slot)

    def stop(self, timeout: float) -> None:
        """Wait up to ``timeout`` seconds in all for the workers to exit, then kill the rest."""
        deadline = time.monotonic() + timeout
        for slot in self._slots:
            process = slot.process
            if process is None:
                continue
            process.join(max(0.0, deadline - time.monotonic()))
            kill_if_alive(process)
            slot.process = None

    def reap(self, queue: Callable[[], OcrJobQueue]) -> None:
        """Time out stuck pages and replace exited workers. ``queue`` is read only on a timeout."""
        for slot in self._slots:
            process = slot.process
            if process is None:
                continue
            if process.is_alive():
                self._check_timeout(slot, process, queue)
            if not process.is_alive():
                self._on_exit(slot, process)

    def pids(self) -> tuple[int, ...]:
        """Process ids of the live workers."""
        return tuple(
            slot.process.pid
            for slot in self._slots
            if slot.process is not None and slot.process.is_alive() and slot.process.pid
        )

    def _spawn(self, slot: Slot) -> None:
        slot.generation += 1
        write_fields(slot.state, [0.0] * SLOT_FIELDS)
        spec = replace(self._template, worker_id=f"w{slot.index}-{slot.generation}")
        process = self._ctx.Process(
            target=worker_main,
            args=(spec, self._results, slot.state),
            name=spec.worker_id,
            daemon=True,
        )
        process.start()
        slot.process = process

    def _check_timeout(
        self, slot: Slot, process: SpawnProcess, queue: Callable[[], OcrJobQueue]
    ) -> None:
        busy_since, file_id, page, attempts = read_fields(slot.state)
        if busy_since <= 0.0 or time.monotonic() - busy_since <= self._page_timeout:
            return
        slot.killed_for_timeout = True
        kill_if_alive(process)
        process.join(JOIN_SECONDS)
        job = OcrJob(file_id=int(file_id), page=int(page), attempts=int(attempts), priority=0)
        fail_quietly(queue(), job, TIMEOUT_CODE)

    def _on_exit(self, slot: Slot, process: SpawnProcess) -> None:
        process.join(JOIN_SECONDS)
        slot.process = None
        crashed = not slot.killed_for_timeout and process.exitcode not in (0, None)
        slot.killed_for_timeout = False
        slot.crashes_in_row = slot.crashes_in_row + 1 if crashed else 0
        if crashed:
            log.warning("OCR worker %d exited with code %s", slot.index, process.exitcode)
        if slot.crashes_in_row >= MAX_CRASHES_IN_ROW:
            log.error(
                "OCR worker %d not restarted: it crashed %d times in a row",
                slot.index,
                slot.crashes_in_row,
            )
            return
        self._spawn(slot)


def kill_if_alive(process: SpawnProcess) -> None:
    """Kill ``process`` if it still runs and wait briefly for it."""
    if process.is_alive():
        process.kill()
        process.join(JOIN_SECONDS)
