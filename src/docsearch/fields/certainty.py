"""Certainty (M15-T05): decide ``sure`` or ``check`` for a find, with the reasons.

``check`` as soon as one reason holds: a doubt from the finder; the value is not labelled; a rival
find has a different value; a second reading disagrees; or the page is a scan and nothing confirms
the value. A wrong value marked ``sure`` is the worst outcome, so every doubt wins. Stored text has
no OCR confidence, so on a scan ``sure`` needs ``agrees is True``. Pure, no I/O.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from docsearch.domain.document_fields import FieldLevel, ReadField, RecordSource
from docsearch.fields.finders.base import Found

# Reason codes of the decision. Doubt codes come from ``fields.finders.base``.
NO_LABEL: Final = "no_label"  # the value is not after a label the rules know
COMPETING_VALUES: Final = "competing_values"  # another find on the page has a different value
CHECK_FAILED: Final = "check_failed"  # a second reading of the value disagrees
UNCONFIRMED_SCAN: Final = "unconfirmed_scan"  # a scan, and nothing confirms the value
LABELLED: Final = "labelled"  # positive: the value is after a known label
CROSS_CHECKED: Final = "cross_checked"  # positive: a second reading agrees


def _rival_values(found: Found, rivals: Sequence[Found]) -> bool:
    """True when a rival has a different value; the same value twice is no rival."""
    return any(rival.value != found.value for rival in rivals)


def _doubt_reasons(
    found: Found,
    *,
    source: RecordSource,
    labelled: bool,
    rivals: Sequence[Found],
    agrees: bool | None,
) -> list[str]:
    """The reasons for ``check``, in the fixed order of this module."""
    reasons: list[str] = list(found.doubts)
    if not labelled:
        reasons.append(NO_LABEL)
    if _rival_values(found, rivals):
        reasons.append(COMPETING_VALUES)
    if agrees is False:
        reasons.append(CHECK_FAILED)
    if source is RecordSource.SCAN and agrees is not True:
        reasons.append(UNCONFIRMED_SCAN)
    return reasons


def judge(
    found: Found,
    *,
    source: RecordSource,
    labelled: bool,
    rivals: Sequence[Found] = (),
    agrees: bool | None = None,
) -> tuple[FieldLevel, tuple[str, ...]]:
    """The level of a find and its reasons.

    ``check`` with the reasons that hold when there are any; otherwise ``sure`` with the positive
    reasons ``labelled`` and ``cross_checked``.
    """
    doubts = _doubt_reasons(found, source=source, labelled=labelled, rivals=rivals, agrees=agrees)
    if doubts:
        return FieldLevel.CHECK, tuple(doubts)
    positive: list[str] = []
    if labelled:
        positive.append(LABELLED)
    if agrees is True:
        positive.append(CROSS_CHECKED)
    return FieldLevel.SURE, tuple(positive)


def to_field(
    name: str,
    found: Found,
    level: FieldLevel,
    reasons: Sequence[str],
    index: int = 0,
) -> ReadField:
    """The read field for a find with its level and reasons."""
    return ReadField(
        name=name,
        raw=found.raw,
        value=found.value,
        page=found.page,
        level=level,
        index=index,
        span=found.span,
        reasons=tuple(reasons),
    )
