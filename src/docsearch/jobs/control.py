"""The OCR run state (run, paused, stopped), stored in the ``control`` table.

The GUI/CLI writes the state; every worker reads it before it claims a job. A missing row
means ``run``. Unknown stored values are an error, never guessed.
"""

from __future__ import annotations

from enum import StrEnum

from docsearch.common.errors import DocSearchError
from docsearch.index.control import read_control, write_control
from docsearch.index.db import IndexConnection

OCR_KEY = "ocr"


class OcrControlError(DocSearchError):
    """The stored OCR run state is not one the code knows."""


class OcrRunState(StrEnum):
    """What the OCR workers should do."""

    RUN = "run"
    PAUSED = "paused"
    STOPPED = "stopped"


class OcrControl:
    """Read and write the OCR run state through one index connection."""

    def __init__(self, conn: IndexConnection) -> None:
        self._conn = conn

    def set_state(self, state: OcrRunState) -> None:
        """Store ``state``. Workers see it before their next claim."""
        write_control(self._conn, OCR_KEY, state.value)

    def get_state(self) -> OcrRunState:
        """Return the stored state; ``RUN`` when none was stored yet."""
        stored = read_control(self._conn, OCR_KEY)
        if stored is None:
            return OcrRunState.RUN
        try:
            return OcrRunState(stored)
        except ValueError:
            raise OcrControlError("stored OCR run state is not recognised") from None
