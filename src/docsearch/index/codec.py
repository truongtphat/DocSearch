"""Conversions between domain values and ``index.db`` column values.

Timestamps are ISO-8601 UTC text with fixed microsecond precision, so that text comparison
in SQL matches time order. Removed-file pages are stored as a zlib-compressed JSON blob.
"""

from __future__ import annotations

import json
import sqlite3
import zlib
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any

from docsearch.domain.enums import TextSource
from docsearch.domain.models import PageRecord
from docsearch.index.db import IndexDatabaseError


def inserted_row_id(cursor: sqlite3.Cursor) -> int:
    """Return the rowid of the last INSERT made through ``cursor``."""
    if cursor.lastrowid is None:
        raise IndexDatabaseError("insert did not return a row id")
    return int(cursor.lastrowid)


def to_db_time(value: datetime) -> str:
    """Format a timezone-aware datetime as UTC text with microseconds (sortable)."""
    if value.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return value.astimezone(UTC).isoformat(timespec="microseconds")


def from_db_time(text: str) -> datetime:
    """Parse the text written by :func:`to_db_time`; the result is timezone-aware."""
    return datetime.fromisoformat(text)


def encode_pages(pages: Iterable[PageRecord]) -> bytes:
    """Serialize pages to a compressed blob (text is kept exactly, including accents)."""
    payload = [
        {
            "n": page.number,
            "o": page.text_original,
            "s": page.text_search,
            "x": page.extra_tokens,
            "src": page.source.value,
            "c": page.ocr_confidence,
        }
        for page in pages
    ]
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return zlib.compress(raw.encode("utf-8"))


def decode_pages(blob: bytes) -> tuple[PageRecord, ...]:
    """Inverse of :func:`encode_pages`. A damaged blob raises :class:`IndexDatabaseError`."""
    try:
        items: list[dict[str, Any]] = json.loads(zlib.decompress(blob).decode("utf-8"))
        return tuple(_page_from_item(item) for item in items)
    except (zlib.error, ValueError, KeyError, TypeError) as exc:
        raise IndexDatabaseError("removed-file text is damaged") from exc


def _page_from_item(item: dict[str, Any]) -> PageRecord:
    confidence = item["c"]
    return PageRecord(
        number=int(item["n"]),
        text_original=str(item["o"]),
        text_search=str(item["s"]),
        extra_tokens=str(item["x"]),
        source=TextSource(item["src"]),
        ocr_confidence=None if confidence is None else float(confidence),
    )
