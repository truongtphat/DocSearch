"""The copy key of a contract record (M15-T22, D-117): equal keys mean copies of one contract.

A key holds the four values two copies share: the contract number (folded with the party-name
fold, white space removed), the set of folded party names (at least two different ones), the
value in minor units and the currency. Tax codes, titles and dates are not part of it. A record
without one of the four values has no key (None); it is a copy only of a record with the same
content hash, which the SQL group expression checks. The key is a SHA-256 digest, so the
database holds no readable text. Nothing here touches the database or logs.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence

from docsearch.domain.document_fields import DocumentRecord, DocumentType
from docsearch.index.field_rows import ListColumns, PartyRow

MIN_PARTY_NAMES = 2


def copy_key(
    record: DocumentRecord,
    columns: ListColumns,
    parties: Sequence[PartyRow],
    fold: Callable[[str], str],
) -> str | None:
    """The copy key of ``record`` from its effective list columns and parties; None if none.

    ``parties`` must carry the folded names (as :func:`party_rows` gives them). Only contracts
    have keys: every other type returns None.
    """
    if record.doc_type is not DocumentType.CONTRACT:
        return None
    number = _number_key(columns.number, fold)
    names = sorted({item.name_key for item in parties if item.name_key is not None})
    if number is None or len(names) < MIN_PARTY_NAMES:
        return None
    if columns.value_minor is None or columns.currency is None:
        return None
    parts = [DocumentType.CONTRACT.value, number, names, columns.value_minor, columns.currency]
    text = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _number_key(number: str | None, fold: Callable[[str], str]) -> str | None:
    """The contract number folded, with every white space character removed; None if empty."""
    if number is None:
        return None
    key = "".join(fold(number).split())
    return key or None
