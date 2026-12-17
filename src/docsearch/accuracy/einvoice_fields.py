"""Field-level accuracy of the e-invoice reader (M13-T13): flatten an invoice, compare, tally.

``flatten`` gives an invoice as named fields with normalized text: Decimal as a plain string
without an exponent, dates ISO, booleans ``true``/``false``. Header and party fields keep their
names (``seller.tax_code``); each line and rate row keeps its position (``line.2.name``), so
the keys are unique per invoice. ``field_key`` drops the positions for the aggregate
(``line.name``).

For one field: TP when the read value equals the truth value; FP when the read value is wrong
or invented; FN when the truth value is missing or different. Precision is TP / (TP + FP) and
recall is TP / (TP + FN); a field with nothing to score gets 1.0. Nothing here reads a file.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal
from enum import Enum

from docsearch.domain.invoice import EInvoice, InvoiceLine, Party, RateSummary

_RECORD = Party | InvoiceLine | RateSummary

_NESTED: frozenset[str] = frozenset({"seller", "buyer", "lines", "rate_summaries"})
_PARTIES: tuple[str, ...] = ("seller", "buyer")


@dataclass(frozen=True, slots=True)
class FieldScore:
    """Counts and rates of one aggregated field name over all files."""

    name: str
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float:
        return _ratio(self.tp, self.tp + self.fp)

    @property
    def recall(self) -> float:
        return _ratio(self.tp, self.tp + self.fn)


def _ratio(part: int, whole: int) -> float:
    return 1.0 if whole == 0 else part / whole


def _text(value: object) -> str:
    """The normalized text of one field value. Decimals never go through float."""
    if isinstance(value, Decimal):
        return format(value.normalize(), "f")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Enum):
        return str(value.value)
    return str(value)


def _record(prefix: str, item: _RECORD) -> dict[str, str]:
    """The non-empty fields of one dataclass instance, keyed ``prefix.name``."""
    values = {f.name: getattr(item, f.name) for f in fields(item)}
    return {f"{prefix}.{name}": _text(value) for name, value in values.items() if value is not None}


def flatten(invoice: EInvoice) -> dict[str, str]:
    """Every field of ``invoice`` as ``name -> normalized text``; empty fields are absent."""
    flat: dict[str, str] = {}
    for item in fields(invoice):
        value = getattr(invoice, item.name)
        if item.name in _NESTED or value is None:
            continue
        flat[item.name] = _text(value)
    for party in _PARTIES:
        flat.update(_record(party, getattr(invoice, party)))
    for position, line in enumerate(invoice.lines, start=1):
        flat.update(_record(f"line.{position}", line))
    for position, rate in enumerate(invoice.rate_summaries, start=1):
        flat.update(_record(f"rate.{position}", rate))
    return flat


def field_key(name: str) -> str:
    """Aggregate name of a flattened field: positions dropped (``line.2.name`` -> ``line.name``)."""
    return ".".join(part for part in name.split(".") if not part.isdigit())


def _count_pair(
    counts: dict[str, list[int]], read: Mapping[str, str], truth: Mapping[str, str]
) -> None:
    """Add one invoice's TP, FP and FN to ``counts`` (``[tp, fp, fn]`` per aggregate name)."""
    for name in sorted(set(read) | set(truth)):
        key = field_key(name)
        slot = counts.setdefault(key, [0, 0, 0])
        read_value = read.get(name)
        truth_value = truth.get(name)
        if truth_value is not None and read_value == truth_value:
            slot[0] += 1
            continue
        if read_value is not None:
            slot[1] += 1
        if truth_value is not None:
            slot[2] += 1


def tally(pairs: Iterable[tuple[Mapping[str, str], Mapping[str, str]]]) -> tuple[FieldScore, ...]:
    """Aggregate (read, truth) flattened invoices into one score per field name, sorted by name."""
    counts: dict[str, list[int]] = {}
    for read, truth in pairs:
        _count_pair(counts, read, truth)
    return tuple(
        FieldScore(name=name, tp=slot[0], fp=slot[1], fn=slot[2])
        for name, slot in sorted(counts.items())
    )
