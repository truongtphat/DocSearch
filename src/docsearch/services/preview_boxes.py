"""OCR word boxes of a page without a text layer, kept in a small LRU cache (M5-T04).

Split out of ``preview.py`` (M8-T14) to keep that module small. The boxes are read by the
configured ``WordBoxEngine`` one page at a time; nothing is stored in the index. Never log the
text.
"""

from __future__ import annotations

from pathlib import Path

from docsearch.common.lru import LruCache
from docsearch.domain.preview import WordBox
from docsearch.ocr.base import OcrSettings, WordBoxEngine

# Pages whose OCR word boxes are kept: the last few pages the user looked at.
BOX_CACHE_PAGES = 20

_Key = tuple[str, int, int, int, str]


class PageBoxes:
    """The OCR word boxes of pages, read on demand and cached by file version and settings."""

    def __init__(self, engine: WordBoxEngine | None, settings: OcrSettings) -> None:
        self._engine = engine
        self._settings = settings
        self._cache: LruCache[_Key, tuple[WordBox, ...]] = LruCache(BOX_CACHE_PAGES)

    def boxes(self, path: Path, page_number: int) -> tuple[WordBox, ...]:
        """OCR word boxes of page ``page_number`` (1-based); ``()`` when no engine is set."""
        if self._engine is None:
            return ()
        key = self._key(path, page_number)
        cached = self._cache.get(key)
        if cached is not None:
            return cached
        boxes = self._engine.ocr_words(path, page_number, self._settings)
        self._cache.put(key, boxes)
        return boxes

    def _key(self, path: Path, page_number: int) -> _Key:
        """Cache key: the page and the file version it was read from, and the OCR settings."""
        stat = path.stat()
        return (
            str(path),
            stat.st_mtime_ns,
            stat.st_size,
            page_number,
            _settings_key(self._settings),
        )


def _settings_key(settings: OcrSettings) -> str:
    """The OCR settings that change the word boxes, as one string for the cache key."""
    return f"{settings.languages}|{settings.dpi}|{settings.psm}|{settings.tessdata_dir}"
