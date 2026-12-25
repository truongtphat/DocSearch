"""The marks and alignments that the list tables of the Invoices and Contracts screens share.

One constant for the mark of a value that is not settled yet, and one rule for the alignment of a
header: right over a number, left over text. The tables draw these; no rule lives here.
"""

from __future__ import annotations

from typing import Final

from PySide6.QtCore import Qt

UNSETTLED_MARK: Final = " ?"  # the mark of the ``contracts`` command for a value not settled yet
ALIGN_RIGHT: Final = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
ALIGN_LEFT: Final = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)


def header_align(right: bool) -> int:
    """A header sits over its column: right over a number, left over text."""
    return ALIGN_RIGHT if right else ALIGN_LEFT


def marked(text: str, settled: bool) -> str:
    """The text with the mark of an unsettled value; an empty text takes no mark."""
    return text if settled or not text else text + UNSETTLED_MARK
