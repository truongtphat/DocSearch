"""Passage preview (M15-T24): the page a read field came from, with its passage marked.

``PassageService.show`` returns a ``PagePreview`` for the page of a ``ReadField``. The passage is
one run of words (see ``passage_words``): the run that ``choose_run`` picks is marked, or nothing
is, so ``match_count`` is 1 when the run is marked and 0 otherwise. The search preview counts its
highlights instead; this one counts runs. Every highlight is ``MatchKind.EXACT``.

A PDF is shown by its page; a field with its own box (M15-T27) is marked with that box, with no
search and no OCR; otherwise its word boxes come from the text layer, else from OCR through the
shared ``PageBoxes`` cache. A Word file is shown on the page of its layout PDF that holds the run,
numbered over the whole document; when Word cannot lay the file out, the text of the unit is shown
with the passage marked and ``layout_note``. Originals are only read. Never log the text or the
passage.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.domain.document_fields import ReadField
from docsearch.domain.enums import FileKind
from docsearch.domain.preview import Highlight, PageRender, WordBox
from docsearch.domain.search_explain import MatchKind
from docsearch.extractors import ExtractorRegistry, PagePreviewer
from docsearch.index.db import IndexConnection
from docsearch.ocr.base import OcrSettings, WordBoxEngine
from docsearch.services.indexing import open_default_index
from docsearch.services.passage_words import (
    box_runs,
    char_runs,
    choose_run,
    document_passage,
    passage_of,
)
from docsearch.services.preview import PREVIEW_WIDTH_PX
from docsearch.services.preview_boxes import PageBoxes
from docsearch.services.preview_errors import PreviewError
from docsearch.services.preview_layout import LAYOUT_PROBE_WIDTH_PX, WordLayout
from docsearch.services.preview_render import (
    WORD_KINDS,
    check_present,
    check_unit,
    read_text_unit,
    sniffed_kind,
    stored_forms,
)
from docsearch.services.preview_result import PagePreview
from docsearch.services.preview_words import highlight_for
from docsearch.text.normalize import Normalizer

_LOG = logging.getLogger(__name__)
_Run = tuple[int, ...] | None  # the boxes of one run; None when a run ends inside a box


class PassageService:
    """The passage of a read field on its page. Constructor injection, as ``PreviewService``."""

    def __init__(
        self,
        *,
        extractors: ExtractorRegistry,
        previewers: Iterable[PagePreviewer],
        normalizer: Normalizer,
        connect: Callable[[], IndexConnection] = open_default_index,
        engine: WordBoxEngine | None = None,
        ocr_settings: OcrSettings | None = None,
        sniffer: Callable[[Path], FileKind] = sniffed_kind,
        word_layout: WordLayout | None = None,
        boxes: PageBoxes | None = None,
    ) -> None:
        self._extractors = extractors
        self._previewers: dict[FileKind, PagePreviewer] = {p.kind: p for p in previewers}
        self._normalizer = normalizer
        self._connect = connect
        settings = OcrSettings() if ocr_settings is None else ocr_settings
        self._boxes = PageBoxes(engine, settings) if boxes is None else boxes
        self._sniffer = sniffer
        self._word_layout = word_layout

    def show(
        self, file_path: Path, field: ReadField, *, width_px: int = PREVIEW_WIDTH_PX
    ) -> PagePreview:
        """The page of ``field`` with its passage marked, or unmarked when it cannot be told.

        Raises :class:`PreviewMissingError` when the file is gone, and :class:`PreviewError` (or
        the ``DocSearchError`` of the reader) when the page cannot be shown.
        """
        check_present(file_path)
        try:
            kind = self._sniffer(file_path)
            previewer = self._previewers.get(kind)
            if previewer is not None:
                return self._page(previewer, file_path, field, width_px)
            layout = self._word_layout
            if kind in WORD_KINDS and layout is not None:
                return self._word(layout, kind, file_path, field, width_px)
            return self._text(kind, file_path, field, layout_note=False)
        except OSError as exc:  # the file was moved or locked after the check above
            raise PreviewError("the file cannot be read", path=file_path) from exc

    # --- page images --------------------------------------------------------------------------
    def _page(
        self, previewer: PagePreviewer, path: Path, field: ReadField, width_px: int
    ) -> PagePreview:
        if field.box is not None:
            return _boxed_page(previewer, path, field.page, field.box, width_px)
        count = previewer.page_count(path)
        check_unit(field.page, count, path)
        unit_form = dict(stored_forms(self._connect, path)).get(field.page, "")
        passage = passage_of(field, unit_form, self._normalizer)
        render = previewer.render(path, field.page, width_px)
        boxes = render.words or self._boxes.boxes(path, field.page)
        runs = box_runs(boxes, passage, self._normalizer)
        chosen = _run_at(runs, choose_run(passage, len(runs)))
        return _page_result(render, boxes, chosen, unit_count=count)

    # --- Word files in their original layout -----------------------------------------------------
    def _word(
        self,
        layout: WordLayout,
        kind: FileKind,
        path: Path,
        field: ReadField,
        width_px: int,
    ) -> PagePreview:
        try:
            pdf = layout.pdf_for(path)
        except DocSearchError as exc:
            _LOG.warning("Word layout unavailable for %s: %s", path, type(exc).__name__)
            return self._text(kind, path, field, layout_note=True)
        previewer = self._previewers.get(FileKind.PDF)
        if previewer is None:
            raise PreviewError("no page previewer for the layout", path=path)
        return self._layout_page(previewer, path, pdf, field, width_px)

    def _layout_page(
        self,
        previewer: PagePreviewer,
        path: Path,
        pdf: Path,
        field: ReadField,
        width_px: int,
    ) -> PagePreview:
        """The layout page that holds the run of ``field``. The layout is read twice: first the
        runs of every page (one page at a time, text layer only), then the one page shown."""
        forms = [form for _, form in stored_forms(self._connect, path)]
        passage = document_passage(field, forms, self._normalizer)
        count = previewer.page_count(pdf)
        per_page = [
            len(box_runs(_layout_words(previewer, pdf, number), passage, self._normalizer))
            for number in range(1, count + 1)
        ]
        page, local = _locate_run(per_page, choose_run(passage, sum(per_page)))
        check_unit(page, count, path)
        render = previewer.render(pdf, page, width_px)
        runs = box_runs(render.words, passage, self._normalizer)
        return _page_result(
            render,
            render.words,
            _run_at(runs, local),
            unit_count=max(field.page, len(forms)),
            layout_page=page,
            layout_page_count=count,
        )

    # --- text units ---------------------------------------------------------------------------
    def _text(
        self, kind: FileKind, path: Path, field: ReadField, *, layout_note: bool
    ) -> PagePreview:
        """The text of the unit with its passage marked: runs are counted in the text itself."""
        count, text = read_text_unit(self._extractors, kind, path, field.page)
        search_text = self._normalizer.normalize_for_search(text)
        unit_form = dict(stored_forms(self._connect, path)).get(field.page, "")
        passage = passage_of(field, unit_form, self._normalizer)
        runs = char_runs(search_text, passage.tokens)
        index = choose_run(passage, len(runs))
        spans = () if index is None else (runs[index],)
        return PagePreview(
            image_png=None,
            text=text,
            highlights=(),
            match_count=len(spans),
            unit_count=count,
            text_spans=spans,
            span_kinds=tuple(MatchKind.EXACT for _ in spans),
            layout_note=layout_note,
        )


def _boxed_page(
    previewer: PagePreviewer, path: Path, page: int, box: Highlight, width_px: int
) -> PagePreview:
    """The page with the field's own box marked: one match, no search and no OCR (M15-T27)."""
    count = previewer.page_count(path)
    check_unit(page, count, path)
    render = previewer.render(path, page, width_px)
    return PagePreview(
        image_png=render.png,
        text=None,
        highlights=(box,),
        match_count=1,
        unit_count=count,
        highlight_kinds=(MatchKind.EXACT,),
    )


def _layout_words(previewer: PagePreviewer, pdf: Path, number: int) -> tuple[WordBox, ...]:
    """The text-layer words of one layout page, read at the smallest width the previewer allows."""
    return previewer.render(pdf, number, LAYOUT_PROBE_WIDTH_PX).words


def _locate_run(per_page: list[int], index: int | None) -> tuple[int, int | None]:
    """The layout page (1-based) of the run ``index`` over the whole layout, and its number on
    that page. Page 1 and no run when there is no run to mark (rule 3)."""
    if index is None:
        return 1, None
    before = 0
    for page, runs in enumerate(per_page, start=1):
        if index < before + runs:
            return page, index - before
        before += runs
    return 1, None


def _run_at(runs: Sequence[_Run], index: int | None) -> _Run:
    """The boxes of run ``index``, or None when there is no such run."""
    if index is None or not 0 <= index < len(runs):
        return None
    return runs[index]


def _page_result(
    render: PageRender,
    boxes: Sequence[WordBox],
    chosen: _Run,
    *,
    unit_count: int,
    layout_page: int | None = None,
    layout_page_count: int | None = None,
) -> PagePreview:
    """The page image with the boxes of the chosen run marked; one run is one match."""
    covered = chosen or ()
    highlights = tuple(
        highlight_for(boxes[index], render.width_pt, render.height_pt) for index in covered
    )
    return PagePreview(
        image_png=render.png,
        text=None,
        highlights=highlights,
        match_count=0 if chosen is None else 1,
        unit_count=unit_count,
        layout_page=layout_page,
        layout_page_count=layout_page_count,
        highlight_kinds=tuple(MatchKind.EXACT for _ in highlights),
    )
