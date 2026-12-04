"""Tests for the OCR protocol, settings, language string and registry. No Tesseract needed."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from docsearch.common.errors import DocSearchError
from docsearch.ocr import builtin_engines
from docsearch.ocr.base import (
    OcrEngineRegistry,
    OcrError,
    OcrRegistryError,
    OcrResult,
    OcrSettings,
    OcrUnavailableError,
    language_string,
)
from docsearch.text.languages import builtin_registry


class FakeEngine:
    """A synthetic OCR engine that never reads a file."""

    def __init__(self, name: str) -> None:
        self.name = name

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        return OcrResult(text="", mean_confidence=None, pdf_page_bytes=None)


class NoMethodEngine:
    """Has a name but no ``ocr_page``; the registry must refuse it."""

    name = "broken"


def _packs(*codes: str) -> tuple[Any, ...]:
    return builtin_registry().enabled(codes)


def test_language_string_for_vietnamese_and_english() -> None:
    assert language_string(_packs("vi", "en")) == "vie+eng"


def test_language_string_for_english_only() -> None:
    assert language_string(_packs("en")) == "eng"


def test_language_string_keeps_pack_order() -> None:
    assert language_string(_packs("en", "vi")) == "eng+vie"


def test_language_string_has_no_duplicates() -> None:
    vi_pack, en_pack = _packs("vi", "en")
    assert language_string((vi_pack, vi_pack, en_pack)) == "vie+eng"


def test_language_string_rejects_no_packs() -> None:
    with pytest.raises(OcrError, match="no OCR language"):
        language_string(())


def test_settings_defaults() -> None:
    settings = OcrSettings()
    assert settings.languages == "vie+eng"
    assert settings.dpi == 300
    assert settings.tessdata_dir is None
    assert settings.want_pdf_page is False


def test_result_holds_text_and_optional_fields() -> None:
    result = OcrResult(text="xin chào", mean_confidence=None, pdf_page_bytes=None)
    assert result.text == "xin chào"
    assert result.mean_confidence is None
    assert result.pdf_page_bytes is None


def test_registry_returns_engines_by_name_in_order() -> None:
    registry = OcrEngineRegistry([FakeEngine("first"), FakeEngine("second")])
    assert registry.names() == ("first", "second")
    assert registry.get("second").name == "second"


def test_registry_unknown_name_raises() -> None:
    registry = OcrEngineRegistry([FakeEngine("only")])
    with pytest.raises(OcrRegistryError, match="unknown OCR engine"):
        registry.get("missing")


def test_registry_rejects_duplicate_name() -> None:
    with pytest.raises(OcrRegistryError, match="registered twice"):
        OcrEngineRegistry([FakeEngine("same"), FakeEngine("same")])


@pytest.mark.parametrize("name", ["", "   "])
def test_registry_rejects_empty_name(name: str) -> None:
    with pytest.raises(OcrRegistryError, match="non-empty"):
        OcrEngineRegistry([FakeEngine(name)])


def test_registry_rejects_engine_without_ocr_page() -> None:
    broken: Any = NoMethodEngine()
    with pytest.raises(OcrRegistryError, match="ocr_page"):
        OcrEngineRegistry([broken])


def test_builtin_engines_are_pymupdf_and_tesseract() -> None:
    assert OcrEngineRegistry(builtin_engines()).names() == ("pymupdf", "tesseract")


@pytest.mark.parametrize("error", [OcrError, OcrUnavailableError, OcrRegistryError])
def test_ocr_errors_are_docsearch_errors(error: type[DocSearchError]) -> None:
    assert issubclass(error, DocSearchError)


def test_unavailable_is_an_ocr_error() -> None:
    assert issubclass(OcrUnavailableError, OcrError)
