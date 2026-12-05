"""Page preview service (M5-T04): one unit of a file as an image or text, with its matches.

A PDF page is rendered to PNG by a ``PagePreviewer``; its matches are rectangles (fractions of
the page) of the words that match the query. A scanned page has no text layer, so its word boxes
come from OCR on demand: the configured ``WordBoxEngine`` reads that one page and the boxes are
kept in a small LRU cache. Nothing is stored in the index. A Word file is shown as text, and its
matches are spans in that text.

Words are matched in search form (the normaliser of the enabled packs), so a preview finds the
same words a search finds. ``matches_in_file`` reads the stored search forms of the file, so
its unit numbers are the ones a search reports. Originals are only read. Never log the text.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from docsearch.common.errors import DocSearchError, UnsupportedFileError
from docsearch.common.lru import LruCache
from docsearch.domain.enums import FileKind
from docsearch.domain.preview import Highlight, WordBox
from docsearch.extractors import ExtractorRegistry, PagePreviewer
from docsearch.index.db import IndexConnection
from docsearch.index.preview_queries import page_search_forms
from docsearch.ocr.base import OcrSettings, WordBoxEngine
from docsearch.scanning.sniff import sniff
from docsearch.services.indexing import open_default_index
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch.text.snippet import find_spans, marked_indexes, split_terms, split_words

PREVIEW_WIDTH_PX = 900
# Pages whose OCR word boxes are kept: the last few pages the user looked at.
BOX_CACHE_PAGES = 20


class PreviewError(DocSearchError):
    """The unit cannot be previewed: damaged, unsupported, or no such unit."""


class PreviewMissingError(PreviewError):
    """The file is no longer at the path the index has for it."""


@dataclass(frozen=True, slots=True)
class PagePreview:
    """What the preview window shows for one unit.

    Attributes:
        image_png: Page image (PNG), or ``None`` for a text unit.
        text: The unit's text (NFC, with accents) for a text unit, else ``None``.
        highlights: Matched words on the page image, as page fractions. Empty for text units.
        match_count: Number of matches on this unit (highlights, or text spans for text units).
        unit_count: Number of units (pages, sections) in the file.
        text_spans: ``(start, end)`` offsets of the matches in ``text``. Empty for page images.
    """

    image_png: bytes | None
    text: str | None
    highlights: tuple[Highlight, ...]
    match_count: int
    unit_count: int
    text_spans: tuple[tuple[int, int], ...] = ()


def _sniffed_kind(path: Path) -> FileKind:
    """The real kind of the file from its content; raises ``PreviewError`` when unsupported."""
    kind = sniff(path).kind
    if kind is FileKind.UNKNOWN:
        raise PreviewError("file type cannot be previewed", path=path)
    return kind


def _clamp(value: float) -> float:
    return min(1.0, max(0.0, value))


class PreviewService:
    """Previews and match lists. Constructor injection: every dependency can be faked in tests."""

    def __init__(
        self,
        *,
        extractors: ExtractorRegistry,
        previewers: Iterable[PagePreviewer],
        normalizer: Normalizer,
        connect: Callable[[], IndexConnection] = open_default_index,
        engine: WordBoxEngine | None = None,
        ocr_settings: OcrSettings | None = None,
        sniffer: Callable[[Path], FileKind] = _sniffed_kind,
    ) -> None:
        self._extractors = extractors
        self._previewers: dict[FileKind, PagePreviewer] = {p.kind: p for p in previewers}
        self._normalizer = normalizer
        self._connect = connect
        self._engine = engine
        self._ocr_settings = OcrSettings() if ocr_settings is None else ocr_settings
        self._sniffer = sniffer
        self._boxes: LruCache[tuple[str, int, int, int, str], tuple[WordBox, ...]] = LruCache(
            BOX_CACHE_PAGES
        )

    def preview(
        self,
        file_path: Path,
        unit_number: int,
        words: Sequence[str],
        *,
        width_px: int = PREVIEW_WIDTH_PX,
    ) -> PagePreview:
        """Preview unit ``unit_number`` (1-based) of ``file_path`` with the matches of ``words``.

        Raises :class:`PreviewMissingError` when the file is gone, and :class:`PreviewError`
        (or the ``DocSearchError`` of the reader) when the unit cannot be shown.
        """
        _check_present(file_path)
        wanted = self._wanted(words)
        try:
            kind = self._sniffer(file_path)
            previewer = self._previewers.get(kind)
            if previewer is not None:
                return self._page_preview(previewer, file_path, unit_number, wanted, width_px)
            return self._text_preview(kind, file_path, unit_number, wanted)
        except OSError as exc:  # the file was moved or locked after the check above
            raise PreviewError("the file cannot be read", path=file_path) from exc

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        """Unit numbers of the file whose stored text has a match for ``words``, ascending."""
        wanted = self._wanted(words)
        if not wanted.words and not wanted.sequences:
            return ()
        conn = self._connect()
        try:
            forms = page_search_forms(conn, file_path)
        finally:
            conn.close()
        return tuple(
            number for number, form in forms if find_spans(form, wanted.words, wanted.sequences)
        )

    # --- page images --------------------------------------------------------------------------
    def _page_preview(
        self,
        previewer: PagePreviewer,
        path: Path,
        unit_number: int,
        wanted: _Wanted,
        width_px: int,
    ) -> PagePreview:
        count = previewer.page_count(path)
        _check_unit(unit_number, count, path)
        render = previewer.render(path, unit_number, width_px)
        boxes = render.words or self._scanned_boxes(path, unit_number)
        marked = self._marked_boxes(boxes, wanted)
        highlights = tuple(
            self._highlight(box, render.width_pt, render.height_pt)
            for index, box in enumerate(boxes)
            if index in marked
        )
        return PagePreview(
            image_png=render.png,
            text=None,
            highlights=highlights,
            match_count=len(highlights),
            unit_count=count,
        )

    def _scanned_boxes(self, path: Path, unit_number: int) -> tuple[WordBox, ...]:
        """OCR word boxes of a page without a text layer, kept in the LRU cache."""
        if self._engine is None:
            return ()
        key = self._box_key(path, unit_number)
        cached = self._boxes.get(key)
        if cached is not None:
            return cached
        boxes = self._engine.ocr_words(path, unit_number, self._ocr_settings)
        self._boxes.put(key, boxes)
        return boxes

    def _box_key(self, path: Path, unit_number: int) -> tuple[str, int, int, int, str]:
        """Cache key: the page and the file version it was read from, and the OCR settings."""
        stat = path.stat()
        settings = self._ocr_settings
        return (str(path), stat.st_mtime_ns, stat.st_size, unit_number, _settings_key(settings))

    def _marked_boxes(self, boxes: Sequence[WordBox], wanted: _Wanted) -> set[int]:
        """Indexes of the boxes to highlight. A phrase or code is marked only where its words
        follow each other, even across boxes (D-061)."""
        tokens: list[str] = []
        owner: list[int] = []
        for index, box in enumerate(boxes):
            for token in split_words(self._normalizer.normalize_for_search(box.text)):
                tokens.append(token)
                owner.append(index)
        marked = marked_indexes(tokens, wanted.words, wanted.sequences)
        return {owner[position] for position in marked}

    @staticmethod
    def _highlight(box: WordBox, width_pt: float, height_pt: float) -> Highlight:
        return Highlight(
            x0=_clamp(box.x0 / width_pt),
            y0=_clamp(box.y0 / height_pt),
            x1=_clamp(box.x1 / width_pt),
            y1=_clamp(box.y1 / height_pt),
        )

    # --- text units ---------------------------------------------------------------------------
    def _text_preview(
        self, kind: FileKind, path: Path, unit_number: int, wanted: _Wanted
    ) -> PagePreview:
        try:
            extractor = self._extractors.resolve(path, kind)
        except UnsupportedFileError as exc:
            raise PreviewError("file type cannot be previewed", path=path) from exc
        count = 0
        found: str | None = None
        for unit in extractor.iter_pages(path):
            count += 1
            if unit.number == unit_number:
                found = unit.text or ""
        if found is None:
            raise PreviewError("no such unit in the file", path=path)
        text = to_nfc(found)
        spans = find_spans(
            self._normalizer.normalize_for_search(text), wanted.words, wanted.sequences
        )
        return PagePreview(
            image_png=None,
            text=text,
            highlights=(),
            match_count=len(spans),
            unit_count=count,
            text_spans=tuple(spans),
        )

    # --- words --------------------------------------------------------------------------------
    def _wanted(self, words: Sequence[str]) -> _Wanted:
        """The query in search form, as the index stores it. Text in double quotes is one
        phrase; a word with separators (a code) is one sequence."""
        terms = [
            self._normalizer.normalize_for_search(match.group(1) or match.group(2) or "")
            for text in words
            for match in _PIECE.finditer(text)
        ]
        single, sequences = split_terms(terms)
        return _Wanted(single, sequences)


_PIECE = re.compile(r'"([^"]*)"?|([^\s"]+)')


@dataclass(frozen=True)
class _Wanted:
    """What to mark: single words, and word sequences that must appear together."""

    words: frozenset[str]
    sequences: frozenset[tuple[str, ...]]


def _check_present(path: Path) -> None:
    if not path.is_file():
        raise PreviewMissingError("file is no longer at this path", path=path)


def _check_unit(unit_number: int, count: int, path: Path) -> None:
    if not 1 <= unit_number <= count:
        raise PreviewError("no such page in the file", path=path)


def _settings_key(settings: OcrSettings) -> str:
    """The OCR settings that change the word boxes, as one string for the cache key."""
    return f"{settings.languages}|{settings.dpi}|{settings.psm}|{settings.tessdata_dir}"
