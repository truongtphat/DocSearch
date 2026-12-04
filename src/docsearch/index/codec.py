"""Conversions between domain values and ``index.db`` column values.

Timestamps are ISO-8601 UTC text with fixed microsecond precision, so that text comparison
in SQL matches time order. Removed-file pages are stored as a zlib-compressed JSON blob.
Saved-search filters are canonical JSON (sorted keys), so equal filters give equal text.
"""

from __future__ import annotations

import json
import sqlite3
import zlib
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Any

from docsearch.domain.enums import TextSource
from docsearch.domain.models import PageRecord
from docsearch.domain.search_spec import FilterSpec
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


def encode_filters(filters: FilterSpec) -> str:
    """Serialize filters to canonical JSON text; equal filters give equal text (M5-T06)."""
    payload = {
        "folder": filters.folder,
        "kinds": list(filters.kinds),
        "modified_from": _day_text(filters.modified_from),
        "modified_to": _day_text(filters.modified_to),
    }
    return json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def decode_filters(text: str) -> FilterSpec:
    """Inverse of :func:`encode_filters`. Damaged text raises :class:`IndexDatabaseError`."""
    try:
        raw: dict[str, Any] = json.loads(text)
        return FilterSpec(
            folder=_optional_text(raw["folder"]),
            kinds=tuple(str(kind) for kind in raw["kinds"]),
            modified_from=_optional_day(raw["modified_from"]),
            modified_to=_optional_day(raw["modified_to"]),
        )
    except (ValueError, KeyError, TypeError) as exc:
        raise IndexDatabaseError("saved search filters are damaged") from exc


def _day_text(value: date | None) -> str | None:
    return None if value is None else value.isoformat()


def _optional_text(value: object) -> str | None:
    return None if value is None else str(value)


def _optional_day(value: object) -> date | None:
    return None if value is None else date.fromisoformat(str(value))
