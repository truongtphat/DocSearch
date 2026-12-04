"""Page previewer protocol: renders one unit of a file as an image for the GUI (M5-T04).

A previewer is a plugin like an extractor: it is listed in ``builtin_previewers()`` and passed to
``PreviewService`` by constructor injection. Only formats that have pages (PDF) have one; Word
previews are plain text and come from the extractor.
"""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from docsearch.domain.enums import FileKind
from docsearch.domain.preview import PageRender


class PagePreviewer(Protocol):
    """A file-type plugin that renders pages. Implementations live in ``extractors/preview_*.py``.

    Attributes:
        kind: The sniffed file kind this previewer renders.
    """

    kind: FileKind

    def page_count(self, path: Path) -> int:
        """Number of pages in the file. Raises ``DocSearchError`` for a file it cannot open."""
        ...

    def render(self, path: Path, unit_number: int, width_px: int) -> PageRender:
        """Render page ``unit_number`` (1-based) about ``width_px`` wide.

        Never writes to ``path``.
        """
        ...
