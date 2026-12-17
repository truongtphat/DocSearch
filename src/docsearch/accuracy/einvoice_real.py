"""Counts-only survey of a real e-invoice folder and the spot-check sheet (M13-T13).

``survey_folder`` streams every ``*.xml`` under a folder once: each file goes through the
``Observer`` and is counted by outcome and reason code, and by the rules it raised. A random
sample of invoices (reservoir sampling, fixed seed, memory bounded by the sample size) is kept
for the spot-check sheet. The survey report holds counts only. The sheet holds the fields the
owner compares with the PDF, so it is written only to ``reports/real/`` (git-ignored).
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path
from typing import Final

from docsearch.accuracy.einvoice_observe import (
    FAILED_OUTCOMES,
    OUTCOME_INVOICE,
    OUTCOME_NOT_INVOICE,
    Observer,
)
from docsearch.domain.invoice import EInvoice

SAMPLE_SIZE: Final = 20
SAMPLE_SEED: Final = 13
XML_SUFFIX: Final = ".xml"


@dataclass(frozen=True, slots=True)
class SpotItem:
    """One sampled invoice: its path relative to the folder, the invoice and its failed rules."""

    name: str
    invoice: EInvoice
    flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SurveyReport:
    """Counts of one folder. ``unaccounted`` must be zero: every file has an outcome."""

    seen: int
    outcomes: tuple[tuple[str, str, int], ...]
    rules: tuple[tuple[str, int], ...]
    read: int
    not_invoice: int
    failed: int
    unaccounted: int


@dataclass(frozen=True, slots=True)
class SurveyResult:
    """The counts of a folder and the sample of its invoices for the spot-check sheet."""

    report: SurveyReport
    sample: tuple[SpotItem, ...]


class _Reservoir:
    """A uniform random sample of fixed size from a stream; holds at most ``size`` items."""

    def __init__(self, size: int, rng: random.Random) -> None:
        self._size = size
        self._rng = rng
        self._seen = 0
        self._items: list[SpotItem] = []

    def offer(self, item: SpotItem) -> None:
        self._seen += 1
        if len(self._items) < self._size:
            self._items.append(item)
            return
        slot = self._rng.randrange(self._seen)
        if slot < self._size:
            self._items[slot] = item

    def items(self) -> tuple[SpotItem, ...]:
        return tuple(self._items)


def iter_xml(root: Path) -> Iterator[Path]:
    """Every ``.xml`` file under ``root``, streamed; the suffix is compared without case."""
    for path in root.rglob("*"):
        if path.suffix.lower() == XML_SUFFIX and path.is_file():
            yield path


def _sum_outcomes(counts: Counter[tuple[str, str]], wanted: tuple[str, ...]) -> int:
    return sum(count for (outcome, _reason), count in counts.items() if outcome in wanted)


def survey_folder(
    root: Path,
    observer: Observer,
    *,
    sample_size: int = SAMPLE_SIZE,
    seed: int = SAMPLE_SEED,
) -> SurveyResult:
    """Read every XML file under ``root`` once and count the outcomes and rules."""
    reservoir = _Reservoir(sample_size, random.Random(seed))
    outcomes: Counter[tuple[str, str]] = Counter()
    rules: Counter[str] = Counter()
    seen = 0
    for path in iter_xml(root):
        seen += 1
        observation = observer.observe(path)
        outcomes[(observation.outcome, observation.reason)] += 1
        rules.update(observation.flags)
        if observation.invoice is not None:
            name = path.relative_to(root).as_posix()
            reservoir.offer(SpotItem(name, observation.invoice, observation.flags))
    read = _sum_outcomes(outcomes, (OUTCOME_INVOICE,))
    not_invoice = _sum_outcomes(outcomes, (OUTCOME_NOT_INVOICE,))
    failed = _sum_outcomes(outcomes, FAILED_OUTCOMES)
    report = SurveyReport(
        seen=seen,
        outcomes=tuple(sorted((o, r, c) for (o, r), c in outcomes.items())),
        rules=tuple(sorted(rules.items())),
        read=read,
        not_invoice=not_invoice,
        failed=failed,
        unaccounted=seen - (read + not_invoice + failed),
    )
    return SurveyResult(report=report, sample=reservoir.items())


def _cell(text: str | None) -> str:
    """One Markdown table cell: one line, pipes escaped; empty for a missing value."""
    if text is None:
        return ""
    return " ".join(text.split()).replace("|", "\\|")


def survey_markdown(report: SurveyReport) -> str:
    """The counts-only survey report: totals, outcomes by reason code, rules raised."""
    lines = [
        "# E-invoice survey (counts only)",
        "",
        f"Files seen: {report.seen}. Read as invoices: {report.read}. "
        f"Other XML: {report.not_invoice}. Failed: {report.failed}. "
        f"Unaccounted: {report.unaccounted}.",
        "",
        "## Outcomes",
        "",
        "| Outcome | Reason code | Files |",
        "|---|---|---|",
    ]
    lines += [f"| {_cell(o)} | {_cell(r)} | {c} |" for o, r, c in report.outcomes]
    lines += ["", "## Rules raised (files)", "", "| Rule | Files |", "|---|---|"]
    lines += [f"| {_cell(code)} | {count} |" for code, count in report.rules]
    return "\n".join(lines) + "\n"


def spotcheck_markdown(items: tuple[SpotItem, ...]) -> str:
    """The sheet the owner checks against the PDFs: one row per sampled invoice, values as read."""
    lines = [
        "# E-invoice spot-check sheet (real data, git-ignored)",
        "",
        "Compare each row with the PDF of the same invoice. Write the field that is wrong.",
        "",
        "| # | File | Form | Serial | Number | Issue date | Seller | Seller tax code "
        "| Buyer | Buyer tax code | Subtotal | VAT total | Total | Rules raised | Owner check |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for number, item in enumerate(items, start=1):
        inv = item.invoice
        lines.append(
            f"| {number} | {_cell(item.name)} | {_cell(inv.form)} | {_cell(inv.serial)} "
            f"| {_cell(inv.number)} | {inv.issue_date.isoformat()} | {_cell(inv.seller.name)} "
            f"| {_cell(inv.seller.tax_code)} | {_cell(inv.buyer.name)} "
            f"| {_cell(inv.buyer.tax_code)} | {_cell(_dec(inv.subtotal))} "
            f"| {_cell(_dec(inv.vat_total))} | {_cell(_dec(inv.total))} "
            f"| {_cell(', '.join(item.flags))} |  |"
        )
    return "\n".join(lines) + "\n"


def _dec(value: Decimal | None) -> str | None:
    return None if value is None else str(value)
