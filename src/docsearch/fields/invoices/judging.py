"""The level of a read field (M15-T13): ``judge`` decides, this module only gathers its inputs.

``read_field`` takes the readings of one field, in reading order: the first is the value, the
others are rivals (a different value). On a scan a name, number, serial or form is sure when its
label matches and every word has the OCR confidence limit; a word below it gives the doubt
``low_confidence``. A span is given when the value is found once in the page text, a box always.
Pure, no I/O. Never log the text passed in.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Final

from docsearch.domain import document_lists as names
from docsearch.domain.document_fields import ReadField, RecordSource, TextSpan
from docsearch.domain.preview import Highlight, WordBox
from docsearch.fields.certainty import CROSS_CHECKED, judge
from docsearch.fields.finders.base import Found
from docsearch.fields.invoices.context import OCR_CONFIDENCE_LIMIT, Reading

CONFIDENT_REASON: Final = "confident_words"
LOW_CONFIDENCE: Final = "low_confidence"  # a scan's word is below the limit: never sure
CONFIDENT_NAMES: Final[frozenset[str]] = frozenset(
    {
        names.INVOICE_FORM,
        names.INVOICE_SERIAL,
        names.INVOICE_NUMBER,
        names.SELLER_NAME,
        names.BUYER_NAME,
    }
)
DEFAULT_LIMIT: Final = OCR_CONFIDENCE_LIMIT
_CLAMP_LOW: Final = 0.0
_CLAMP_HIGH: Final = 1.0


def _span(reading: Reading) -> TextSpan | None:
    """The span of the passage when it occurs exactly once in the page text."""
    text = reading.page.text
    first = text.find(reading.raw)
    if not reading.raw or first < 0 or text.find(reading.raw, first + 1) >= 0:
        return None
    return TextSpan(first, first + len(reading.raw))


def _box(reading: Reading) -> Highlight:
    """The rectangle around the words, as fractions of the page."""
    page = reading.page
    x0 = min(word.x0 for word in reading.words) / page.width_pt
    y0 = min(word.y0 for word in reading.words) / page.height_pt
    x1 = max(word.x1 for word in reading.words) / page.width_pt
    y1 = max(word.y1 for word in reading.words) / page.height_pt
    return Highlight(x0=_clamp(x0), y0=_clamp(y0), x1=_clamp(x1), y1=_clamp(y1))


def _clamp(value: float) -> float:
    return min(_CLAMP_HIGH, max(_CLAMP_LOW, value))


def _found(reading: Reading, extra: tuple[str, ...] = ()) -> Found:
    """The reading as a ``Found`` for ``judge``. Only its value and doubts are used there; the
    span is the true one when it exists, else the length of the passage."""
    span = _span(reading) or TextSpan(0, len(reading.raw))
    return Found(
        value=reading.value,
        raw=reading.raw,
        page=reading.page.number,
        span=span,
        doubts=(*reading.doubts, *extra),
    )


def all_confident(words: Sequence[WordBox], limit: float) -> bool:
    """True when every word has a measured OCR confidence at or above ``limit``."""
    return all(word.confidence is not None and word.confidence >= limit for word in words)


def _confident(name: str, main: Reading, source: RecordSource, limit: float) -> bool:
    """A scan's name, number, serial or form whose label matches and every word is confident."""
    if source is not RecordSource.SCAN or name not in CONFIDENT_NAMES or not main.labelled:
        return False
    return all_confident(main.words, limit)


def read_field(
    name: str, readings: Sequence[Reading], source: RecordSource, limit: float
) -> ReadField | None:
    """The read field of ``name`` from its readings, or None when there are none.

    On a scan a value with one word below ``limit`` (or not measured) carries the doubt
    ``low_confidence``: it is ``check`` whatever the agreement says.
    """
    if not readings:
        return None
    ordered = sorted(readings, key=lambda item: item.top_left)
    main = ordered[0]
    rivals = [_found(item) for item in ordered[1:] if item.value != main.value]
    low = source is RecordSource.SCAN and not all_confident(main.words, limit)
    confident = _confident(name, main, source, limit) and main.agrees is None
    agrees = True if confident else main.agrees
    level, reasons = judge(
        _found(main, (LOW_CONFIDENCE,) if low else ()),
        source=source,
        labelled=main.labelled,
        rivals=rivals,
        agrees=agrees,
    )
    if confident:
        reasons = tuple(CONFIDENT_REASON if item == CROSS_CHECKED else item for item in reasons)
    return ReadField(
        name=name,
        raw=main.raw,
        value=main.value,
        page=main.page.number,
        level=level,
        span=_span(main),
        box=_box(main),
        reasons=reasons,
    )
