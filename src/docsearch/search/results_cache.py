"""Last search results, kept so ``docsearch open N`` can find hit N (M2-T11).

The cache stores only what opening a file needs: the rank number, the file path and the page
(or section) number. Snippet text is never written here. The file lives in the app data
folder and is replaced atomically, so a crash leaves either the old or the new version.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import app_data_dir

CACHE_FILE_NAME = "last_results.json"
FORMAT_VERSION = 1


class ResultsCacheError(DocSearchError):
    """No usable list of last results: none saved yet, unreadable, or the number is unknown."""


@dataclass(frozen=True, slots=True)
class CachedHit:
    """One entry of the last results.

    Attributes:
        number: Rank number shown to the user (1-based across all pages of results).
        path: Path of the file that holds the hit.
        page: Page, section or sheet number of the hit.
    """

    number: int
    path: Path
    page: int


def results_cache_path() -> Path:
    """The cache file in the app data folder (the folder is created when first needed)."""
    return app_data_dir() / CACHE_FILE_NAME


def save_results(target: Path, hits: Sequence[CachedHit]) -> None:
    """Replace the cache at ``target`` with ``hits``. Raises :class:`ResultsCacheError`."""
    payload = {
        "version": FORMAT_VERSION,
        "hits": [{"number": hit.number, "path": str(hit.path), "page": hit.page} for hit in hits],
    }
    _write_atomic(target, json.dumps(payload, ensure_ascii=False, indent=2) + "\n")


def load_results(source: Path) -> tuple[CachedHit, ...]:
    """Read the cache at ``source``. Raises :class:`ResultsCacheError` when it is absent or bad."""
    try:
        raw = source.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ResultsCacheError("no search results yet: run docsearch search first") from None
    except OSError as exc:
        raise ResultsCacheError("cannot read the last search results", path=source) from exc
    try:
        payload: Any = json.loads(raw)
        return _parse_payload(payload)
    except (ValueError, KeyError, TypeError):
        raise ResultsCacheError("last search results are unreadable: run search again") from None


def find_hit(hits: Sequence[CachedHit], number: int) -> CachedHit:
    """The entry with rank ``number``. Raises :class:`ResultsCacheError` when there is none."""
    for hit in hits:
        if hit.number == number:
            return hit
    raise ResultsCacheError(f"no result {number} in the last search")


def _parse_payload(payload: Any) -> tuple[CachedHit, ...]:
    """Validate the decoded JSON; any shape problem raises ``ValueError`` or ``TypeError``."""
    if not isinstance(payload, dict) or payload.get("version") != FORMAT_VERSION:
        raise ValueError("unknown cache format")
    entries = payload["hits"]
    if not isinstance(entries, list):
        raise TypeError("hits must be a list")
    return tuple(_parse_entry(entry) for entry in entries)


def _parse_entry(entry: Any) -> CachedHit:
    if not isinstance(entry, dict):
        raise TypeError("hit must be an object")
    number, page, path = entry["number"], entry["page"], entry["path"]
    if not (isinstance(number, int) and isinstance(page, int) and isinstance(path, str)):
        raise TypeError("hit fields have the wrong types")
    return CachedHit(number=number, path=Path(path), page=page)


def _write_atomic(target: Path, text: str) -> None:
    """Write ``text`` to a temporary file next to ``target``, then move it over ``target``."""
    tmp_name: str | None = None
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        handle, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=target.name, suffix=".tmp")
        with os.fdopen(handle, "w", encoding="utf-8") as stream:
            stream.write(text)
        Path(tmp_name).replace(target)
    except OSError as exc:
        if tmp_name is not None:
            _discard(tmp_name)
        raise ResultsCacheError("cannot save the search results", path=target) from exc


def _discard(name: str) -> None:
    try:
        Path(name).unlink()
    except OSError:
        # The temporary file is only a leftover; the caller already reports the real failure.
        return
