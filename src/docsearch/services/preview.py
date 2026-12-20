"""Page preview service (M5-T04): one unit of a file as an image or text, with its matches.

A PDF page is rendered to PNG by a ``PagePreviewer``; its matches are rectangles (fractions of
the page) of the words that match the query. A scanned page has no text layer, so its word boxes
come from OCR on demand: the configured ``WordBoxEngine`` reads that one page and the boxes are
kept in a small LRU cache. Nothing is stored in the index. A Word file is shown as Word lays it
out (``preview_layout``), or as text with spans for its matches when Word cannot; Excel as text.

Words are matched in search form (the normaliser of the enabled packs), so a preview finds the
same words a search finds. ``matches_in_file`` reads the stored search forms of the file, so
its unit numbers are the ones a search reports. Originals are only read. Never log the text.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from pathlib import Path

from docsearch.common.errors import DocSearchError, UnsupportedFileError
from docsearch.domain.enums import FileKind
from docsearch.extractors import ExtractorRegistry, PagePreviewer
from docsearch.index.db import IndexConnection
from docsearch.index.preview_queries import page_search_forms
from docsearch.ocr.base import OcrSettings, WordBoxEngine
from docsearch.scanning.sniff import sniff
from docsearch.services.indexing import open_default_index
from docsearch.services.preview_boxes import PageBoxes
from docsearch.services.preview_errors import PreviewError as PreviewError  # noqa: PLC0414 - re-export
from docsearch.services.preview_errors import PreviewMissingError as PreviewMissingError  # noqa: PLC0414 - re-export
from docsearch.services.preview_layout import WordLayout, locate_layout_page
from docsearch.services.preview_result import PagePreview
from docsearch.services.preview_words import (
    Wanted,
    classify_word,
    highlight_for,
    highlight_kinds,
    marked_boxes,
    wanted_from_query,
)
from docsearch.text.normalize import Normalizer, to_nfc
from docsearch.text.snippet import find_spans

PREVIEW_WIDTH_PX = 900
WORD_KINDS = frozenset({FileKind.DOCX, FileKind.DOC})
_LOG = logging.getLogger(__name__)
# PagePreview moved to preview_result (M8-T14); it stays importable from here.
__all__ = [
    "PREVIEW_WIDTH_PX",
    "PagePreview",
    "PreviewError",
    "PreviewMissingError",
    "PreviewService",
]


def _sniffed_kind(path: Path) -> FileKind:
    """The real kind of the file from its content; raises ``PreviewError`` when unsupported."""
    kind = sniff(path).kind
    if kind is FileKind.UNKNOWN:
        raise PreviewError("file type cannot be previewed", path=path)
    return kind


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
        word_layout: WordLayout | None = None,
    ) -> None:
        self._extractors = extractors
        self._previewers: dict[FileKind, PagePreviewer] = {p.kind: p for p in previewers}
        self._normalizer = normalizer
        self._connect = connect
        self._ocr_settings = OcrSettings() if ocr_settings is None else ocr_settings
        self._boxes = PageBoxes(engine, self._ocr_settings)
        self._sniffer = sniffer
        self._word_layout = word_layout

    def preview(
        self,
        file_path: Path,
        unit_number: int,
        words: Sequence[str],
        *,
        width_px: int = PREVIEW_WIDTH_PX,
    ) -> PagePreview:
        """Preview unit ``unit_number`` (1-based) of ``file_path`` with the matches of ``words``.

        A Word file is shown in its original layout when a ``WordLayout`` is set; if Word cannot
        lay it out, its text is shown with ``layout_note``. Raises :class:`PreviewMissingError`
        when the file is gone, and :class:`PreviewError` (or the ``DocSearchError`` of the
        reader) when the unit cannot be shown.
        """
        _check_present(file_path)
        wanted = wanted_from_query(words, self._normalizer)
        try:
            kind = self._sniffer(file_path)
            previewer = self._previewers.get(kind)
            if previewer is not None:
                return self._page_preview(previewer, file_path, unit_number, wanted, width_px)
            if kind in WORD_KINDS and self._word_layout is not None:
                return self._word_preview(
                    self._word_layout,
                    kind,
                    file_path,
                    unit_number,
                    wanted,
                    width_px=width_px,
                )
            return self._text_preview(kind, file_path, unit_number, wanted)
        except OSError as exc:  # the file was moved or locked after the check above
            raise PreviewError("the file cannot be read", path=file_path) from exc

    def matches_in_file(self, file_path: Path, words: Sequence[str]) -> tuple[int, ...]:
        """Unit numbers of the file whose stored text has a match for ``words``, ascending."""
        wanted = wanted_from_query(words, self._normalizer)
        if not wanted.words and not wanted.sequences:
            return ()
        return tuple(
            number
            for number, form in self._stored_forms(file_path)
            if find_spans(form, wanted.words, wanted.sequences)
        )

    def needs_layout(self, file_path: Path) -> bool:
        """True when a Word file must be laid out by Word first (no current cached PDF).

        The view model asks this on the UI thread before a load, so it reads the file's header
        and the cache entry only; it never starts Word.
        """
        layout = self._word_layout
        if layout is None or not self._is_word(file_path):
            return False
        return layout.cached(file_path) is None

    def _is_word(self, file_path: Path) -> bool:
        try:
            return self._sniffer(file_path) in WORD_KINDS
        except (OSError, DocSearchError):
            return False

    def _stored_forms(self, file_path: Path) -> tuple[tuple[int, str], ...]:
        conn = self._connect()
        try:
            return page_search_forms(conn, file_path)
        finally:
            conn.close()

    # --- page images --------------------------------------------------------------------------
    def _page_preview(
        self,
        previewer: PagePreviewer,
        path: Path,
        unit_number: int,
        wanted: Wanted,
        width_px: int,
    ) -> PagePreview:
        count = previewer.page_count(path)
        _check_unit(unit_number, count, path)
        preview = self._render_page(
            previewer, path, page_number=unit_number, wanted=wanted, width_px=width_px
        )
        return replace(preview, unit_count=count)

    def _render_page(
        self,
        previewer: PagePreviewer,
        path: Path,
        *,
        page_number: int,
        wanted: Wanted,
        width_px: int,
    ) -> PagePreview:
        """Page ``page_number`` (already checked) with its highlights. ``unit_count`` is 0 here;
        the caller sets it, because a Word layout page is not a unit of the index."""
        render = previewer.render(path, page_number, width_px)
        boxes = render.words or self._boxes.boxes(path, page_number)
        marked = marked_boxes(boxes, wanted, self._normalizer)
        highlights = tuple(
            highlight_for(box, render.width_pt, render.height_pt)
            for index, box in enumerate(boxes)
            if index in marked
        )
        return PagePreview(
            image_png=render.png,
            text=None,
            highlights=highlights,
            match_count=len(highlights),
            unit_count=0,
            highlight_kinds=highlight_kinds(boxes, marked, wanted, self._normalizer),
        )

    # --- Word files in their original layout (M8-T14) ----------------------------------------
    def _word_preview(
        self,
        layout: WordLayout,
        kind: FileKind,
        path: Path,
        unit_number: int,
        wanted: Wanted,
        *,
        width_px: int,
    ) -> PagePreview:
        try:
            pdf = layout.pdf_for(path)
        except DocSearchError as exc:
            _LOG.warning("Word layout unavailable for %s: %s", path, type(exc).__name__)
            return replace(self._text_preview(kind, path, unit_number, wanted), layout_note=True)
        previewer = self._previewers.get(FileKind.PDF)
        if previewer is None:
            raise PreviewError("no page previewer for the layout", path=path)
        return self._layout_preview(
            previewer, path, pdf, unit_number=unit_number, wanted=wanted, width_px=width_px
        )

    def _layout_preview(
        self,
        previewer: PagePreviewer,
        path: Path,
        pdf: Path,
        *,
        unit_number: int,
        wanted: Wanted,
        width_px: int,
    ) -> PagePreview:
        """The layout page that holds the match of ``unit_number``, rendered with highlights."""
        unit_forms = [form for _, form in self._stored_forms(path)]
        page, count = locate_layout_page(
            previewer,
            pdf,
            unit_forms,
            unit_number,
            wanted=wanted,
            normalizer=self._normalizer,
        )
        _check_unit(page, count, path)
        preview = self._render_page(
            previewer, pdf, page_number=page, wanted=wanted, width_px=width_px
        )
        return replace(
            preview,
            unit_count=max(unit_number, len(unit_forms)),
            layout_page=page,
            layout_page_count=count,
        )

    # --- text units ---------------------------------------------------------------------------
    def _text_preview(
        self, kind: FileKind, path: Path, unit_number: int, wanted: Wanted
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
            span_kinds=tuple(classify_word(text[start:end], wanted.typed) for start, end in spans),
        )


def _check_present(path: Path) -> None:
    if not path.is_file():
        raise PreviewMissingError("file is no longer at this path", path=path)


def _check_unit(unit_number: int, count: int, path: Path) -> None:
    if not 1 <= unit_number <= count:
        raise PreviewError("no such page in the file", path=path)
