"""English language pack: Tesseract code eng, no fold map and no legacy encodings."""

from __future__ import annotations

from types import MappingProxyType

from docsearch.text.languages.base import StaticLanguagePack

PACK = StaticLanguagePack(
    code="en",
    tesseract_code="eng",
    fold_map=MappingProxyType({}),
    legacy_converters=(),
)
