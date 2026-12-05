"""File-type plugins that turn a document into pages of text (PDF, Word, Excel).

Protocol and registry.

`ExtractorRegistry` is built by the composition root (`builtin_registry()` for the shipped
extractors) and passed on by constructor injection. Adding a file type means adding a module
and listing its extractor in `builtin_extractors()`; no other core code changes.
"""

from __future__ import annotations

from docsearch.extractors.base import Extractor, ExtractorRegistry, ExtractorRegistryError
from docsearch.extractors.doc_fallback import FallbackDocExtractor
from docsearch.extractors.docx import DocxExtractor
from docsearch.extractors.pdf import PdfExtractor
from docsearch.extractors.preview_base import PagePreviewer
from docsearch.extractors.preview_pdf import PdfPagePreviewer
from docsearch.extractors.xlsx import XlsxExtractor

__all__ = [
    "Extractor",
    "ExtractorRegistry",
    "ExtractorRegistryError",
    "PagePreviewer",
    "builtin_extractors",
    "builtin_previewers",
    "builtin_registry",
]


def builtin_extractors() -> tuple[Extractor, ...]:
    """The extractors shipped with DocSearch: PDF, Word (.docx), legacy .doc (Word, then
    LibreOffice; see ``FallbackDocExtractor``) and Excel (.xlsx, one unit per visible sheet)."""
    return (PdfExtractor(), DocxExtractor(), FallbackDocExtractor(), XlsxExtractor())


def builtin_registry() -> ExtractorRegistry:
    """A new registry holding the shipped extractors."""
    return ExtractorRegistry(builtin_extractors())


def builtin_previewers() -> tuple[PagePreviewer, ...]:
    """The page previewers shipped with DocSearch (M5-T04): PDF pages."""
    return (PdfPagePreviewer(),)
