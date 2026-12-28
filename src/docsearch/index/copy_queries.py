"""SQL of the copies of a contract (M15-T22, D-117): the group, the copy counts and the totals.

A group is one contract: the records with the same copy key, or, without a key, the records
with the same content hash. ``GROUP_KEY`` is the one definition of that group. The copy count of
a record is written as two correlated counts, one per branch, so each uses an index. Totals are
streamed group by group: a group holds only its own members in memory. Nothing here logs.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from itertools import groupby

from docsearch.domain.document_lists import DocumentTotals
from docsearch.index.invoice_rows import from_minor

# The group of a record ``r``: its copy key, or ``hash:`` and its content hash. A key is a hex
# digest and never contains a colon, so the two forms cannot collide.
GROUP_KEY = "COALESCE(r.copy_key, 'hash:' || r.content_hash)"

# How many other records of the same type are copies of record ``r``. Keyed records count the
# same key (index document_records_copy); keyless ones count the same hash among keyless records.
# The keyless branch names its index: without statistics, the planner picks document_records_copy
# (all keyless records of the type, read for each row) once document_records_check exists (M15-T42).
COPY_COUNT = (
    "CASE WHEN r.copy_key IS NULL THEN (SELECT COUNT(*) FROM document_records o "
    "INDEXED BY document_records_hash "
    "WHERE o.doc_type = r.doc_type AND o.copy_key IS NULL AND o.content_hash = r.content_hash "
    "AND o.id <> r.id) ELSE (SELECT COUNT(*) FROM document_records o "
    "WHERE o.doc_type = r.doc_type AND o.copy_key = r.copy_key AND o.id <> r.id) END"
)

_COPY_PAIRS = (
    "SELECT o.id, o.file_id FROM document_records o JOIN document_records r ON r.id = ? "
    "WHERE o.doc_type = r.doc_type AND o.id <> r.id AND CASE WHEN r.copy_key IS NULL "
    "THEN o.copy_key IS NULL AND o.content_hash = r.content_hash "
    "ELSE o.copy_key = r.copy_key END ORDER BY o.id"
)

_GROUP_ROWS = (
    "SELECT r.currency, r.value_settled, r.value_minor, "
    f"{GROUP_KEY} FROM document_records r "
    "WHERE {where} AND r.currency IS NOT NULL AND r.value IS NOT NULL ORDER BY "
    f"{GROUP_KEY}"
)

# (currency, value_settled, value_minor) of one member of a group. The minor units are None when
# they cannot hold the amount exactly; such a member is never settled.
Member = tuple[str, int, int | None]


def copy_pairs(conn: sqlite3.Connection, record_id: int) -> tuple[tuple[int, int], ...]:
    """(record id, file id) of the other copies of record ``record_id``, by record id."""
    rows = conn.execute(_COPY_PAIRS, (record_id,)).fetchall()
    return tuple((int(str(row[0])), int(str(row[1]))) for row in rows)


def group_totals(
    conn: sqlite3.Connection, where: str, params: Sequence[object]
) -> tuple[DocumentTotals, ...]:
    """Per currency: contracts in the total, their exact sum, the ones to check, the copies.

    ``where`` is a condition on ``r`` with its parameters. A group with a settled member is
    counted once for each distinct settled value; a group with only unsettled members is one
    value to check, per currency.
    """
    rows = conn.execute(_GROUP_ROWS.format(where=where), tuple(params))
    tally = _Tally()
    for _group, members in groupby(rows, key=lambda row: str(row[3])):
        tally.add_group([_member(row) for row in members])
    return tally.totals()


def _member(row: Iterable[object]) -> Member:
    currency, settled, minor = tuple(row)[:3]
    return str(currency), int(str(settled)), None if minor is None else int(str(minor))


@dataclass
class _Tally:
    """Totals per currency, filled one group at a time."""

    counts: Counter[str] = field(default_factory=Counter)
    sums: Counter[str] = field(default_factory=Counter)
    to_check: Counter[str] = field(default_factory=Counter)
    copies: Counter[str] = field(default_factory=Counter)

    def add_group(self, members: list[Member]) -> None:
        """Count one group: its settled values, or else one value to check per currency."""
        per_currency = Counter(currency for currency, _, _ in members)
        settled = {
            (currency, minor)
            for currency, flag, minor in members
            if flag == 1 and minor is not None
        }
        if settled:
            counted = Counter(currency for currency, _ in settled)
            for currency, minor in settled:
                self.counts[currency] += 1
                self.sums[currency] += minor
        else:
            counted = Counter({currency: 1 for currency in per_currency})
            self.to_check.update(per_currency.keys())
        for currency, members_here in per_currency.items():
            self.copies[currency] += members_here - counted[currency]

    def totals(self) -> tuple[DocumentTotals, ...]:
        """One line per currency seen, sorted by code."""
        codes = sorted(set(self.counts) | set(self.to_check) | set(self.copies))
        return tuple(
            DocumentTotals(
                currency=code,
                count=self.counts[code],
                total=from_minor(self.sums[code]),
                to_check=self.to_check[code],
                copies=self.copies[code],
            )
            for code in codes
        )
