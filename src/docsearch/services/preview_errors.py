"""The errors of the page preview (M5-T04, split out of ``preview.py`` in M14-T07).

``preview.py`` re-exports both classes, so existing imports keep working.
"""

from __future__ import annotations

from docsearch.common.errors import DocSearchError


class PreviewError(DocSearchError):
    """The unit cannot be previewed: damaged, unsupported, or no such unit."""


class PreviewMissingError(PreviewError):
    """The file is no longer at the path the index has for it."""
