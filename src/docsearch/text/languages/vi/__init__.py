"""Vietnamese language pack.

Fold map: đ/Đ -> d (D-004, 1:1). Tesseract code: vie. Legacy VNI / TCVN3 detection lives in
`legacy_fonts.py` (M1-T06); its converters are registered here by M4-T04, so there are none yet.
"""

from __future__ import annotations

from types import MappingProxyType

from docsearch.text.languages.base import StaticLanguagePack

PACK = StaticLanguagePack(
    code="vi",
    tesseract_code="vie",
    fold_map=MappingProxyType({"đ": "d", "Đ": "d"}),
    legacy_converters=(),
)
