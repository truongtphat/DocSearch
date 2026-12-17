"""Is OCR usable right now? The probe behind the automatic retry of pages (M13-T17, D-097).

The probe never reads a page. It only checks that the Tesseract program and the language files
of the settings are there. The code it returns is stored and shown; the exception message is
never used, because it is not needed and may hold text.
"""

from __future__ import annotations

from typing import Final

from docsearch.ocr.base import (
    OcrSettings,
    OcrUnavailableError,
    check_language_data,
    find_tesseract_exe,
)
from docsearch.ocr.tesseract_engine import tessdata_folder

TESSERACT_MISSING: Final = "tesseract_missing"
LANGUAGE_DATA_MISSING: Final = "language_data_missing"


def unavailable_reason(settings: OcrSettings) -> str | None:
    """None when Tesseract and every language file of ``settings`` are present; else a code.

    Uses ``find_tesseract_exe`` and ``check_language_data`` (with the folder from
    ``tessdata_folder``) and tells which one failed. An empty language code in the settings is
    a configuration error and propagates.
    """
    try:
        find_tesseract_exe(settings.tesseract_exe)
    except OcrUnavailableError:
        return TESSERACT_MISSING
    try:
        check_language_data(tessdata_folder(settings), settings.languages)
    except OcrUnavailableError:
        return LANGUAGE_DATA_MISSING
    return None
