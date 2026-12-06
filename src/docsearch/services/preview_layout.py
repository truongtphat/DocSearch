"""Original layout of Word files in the preview (M8-T14): the Word PDF and the page mapping.

A Word file is shown as Word lays it out. ``WordLayout`` gives the PDF rendering of a file from
the preview cache (made by Word on the first use, see M8-T13). ``layout_page_for`` maps the unit
of a search hit (a section of the index) to the page of that PDF where the same match is. Pure
functions, no I/O, except ``layout_page_forms`` which reads the words of the PDF one page at a
time. Never log the text.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Protocol

from docsearch.extractors import PagePreviewer
from docsearch.platform.office_convert import ConversionError
from docsearch.services.preview_cache import PreviewCache
from docsearch.services.preview_words import Wanted
from docsearch.text.normalize import Normalizer
from docsearch.text.snippet import find_spans, split_words

# The words of a page are needed, not its picture: the smallest render the previewer allows.
LAYOUT_PROBE_WIDTH_PX = 16

Key = tuple[str, ...]


class PdfMaker(Protocol):
    """Makes a PDF rendering of a Word file. ``WordConverter`` satisfies it; tests fake it."""

    def is_available(self) -> bool:
        """True when the converter can run here (Word is installed)."""
        ...

    def convert_to_pdf(self, source: Path, target: Path) -> None:
        """Write a PDF rendering of ``source`` to ``target``. Never changes ``source``."""
        ...


class WordLayout:
    """The PDF rendering of each Word file, from the preview cache, made on first use."""

    def __init__(self, cache: PreviewCache, maker: PdfMaker) -> None:
        self._cache = cache
        self._maker = maker

    def cached(self, path: Path) -> Path | None:
        """The cached PDF of ``path`` when it is current; ``None`` when it must be made."""
        return self._cache.get(path)

    def pdf_for(self, path: Path) -> Path:
        """The PDF of ``path``: the cached one, or a new rendering made by Word.

        Raises ``ConversionError`` when Word is not installed or cannot convert the file, and
        ``EncryptedFileError`` for a password-protected file (both ``DocSearchError``).
        """
        cached = self._cache.get(path)
        if cached is not None:
            return cached
        if not self._maker.is_available():
            raise ConversionError("Word is not installed", path=path)
        return self._cache.put(path, lambda target: self._maker.convert_to_pdf(path, target))


def _keys(search_text: str, wanted: Wanted) -> list[Key]:
    """The matches of ``wanted`` in ``search_text``, in text order, as their words."""
    spans = find_spans(search_text, wanted.words, wanted.sequences)
    return [tuple(split_words(search_text[start:end])) for start, end in spans]


def layout_page_for(
    unit_forms: Sequence[str],
    unit_number: int,
    page_forms: Iterable[str],
    wanted: Wanted,
) -> int:
    """The layout page (1-based) that shows the first match of ``wanted`` in unit ``unit_number``.

    ``unit_forms`` are the search forms of the units in order (index 0 is unit 1). The match is
    the first one in the unit; its occurrence number ``n`` counts the same match in the units
    before and in the unit itself. ``page_forms`` are the search forms of the layout pages in
    order, read lazily: reading stops at the page holding the n-th occurrence. Returns 1 when
    the unit has no match or the match is not found in the layout.
    """
    if not 1 <= unit_number <= len(unit_forms):
        return 1
    here = _keys(unit_forms[unit_number - 1], wanted)
    if not here:
        return 1
    key = here[0]
    target = 1 + sum(_keys(form, wanted).count(key) for form in unit_forms[: unit_number - 1])
    seen = 0
    for page_number, form in enumerate(page_forms, start=1):
        seen += _keys(form, wanted).count(key)
        if seen >= target:
            return page_number
    return 1


def layout_page_forms(
    previewer: PagePreviewer, pdf: Path, normalizer: Normalizer, count: int
) -> Iterator[str]:
    """Search form of each page of ``pdf`` (its text layer words, joined by spaces), in order."""
    for page_number in range(1, count + 1):
        render = previewer.render(pdf, page_number, LAYOUT_PROBE_WIDTH_PX)
        yield normalizer.normalize_for_search(" ".join(box.text for box in render.words))


def locate_layout_page(
    previewer: PagePreviewer,
    pdf: Path,
    unit_forms: Sequence[str],
    unit_number: int,
    *,
    wanted: Wanted,
    normalizer: Normalizer,
) -> tuple[int, int]:
    """The layout page (1-based) for the match of unit ``unit_number`` in ``pdf``, and the
    number of pages of ``pdf``. The page is 1 when the match is not found (``layout_page_for``)."""
    count = previewer.page_count(pdf)
    pages = layout_page_forms(previewer, pdf, normalizer, count)
    return layout_page_for(unit_forms, unit_number, pages, wanted), count
