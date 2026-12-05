"""OCR engine protocol, settings, result, errors and registry.

An OCR engine reads one page of a PDF and returns its recognised text from one OCR pass.
Engines are plugins: they are passed to ``OcrEngineRegistry`` by constructor injection, so
there is no global state and tests can register fakes. The Tesseract language string is built
from the enabled language packs by :func:`language_string`; no other code writes it.
"""

from __future__ import annotations

import os
import shutil
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

from docsearch.common.errors import DocSearchError
from docsearch.common.paths import is_frozen, resource_dir
from docsearch.domain.preview import WordBox
from docsearch.text.languages.base import LanguagePack

DEFAULT_LANGUAGES = "vie+eng"
DEFAULT_DPI = 300
LANGUAGE_SEPARATOR = "+"
TRAINED_DATA_SUFFIX = ".traineddata"
TESSERACT_EXECUTABLE_NAME = "tesseract"
DEFAULT_TESSERACT_EXECUTABLE = Path(r"C:\Program Files\Tesseract-OCR\tesseract.exe")
TESSDATA_ENV = "TESSDATA_PREFIX"
# Packaged build (M6-T09): Tesseract and its language data sit under the resource folder.
TESSERACT_DIR_NAME = "tesseract"
TESSDATA_DIR_NAME = "tessdata"
# Orientation (OSD) data comes with the fast model; the build bundles it there.
OSD_TESSDATA_MODEL = "fast"


class OcrError(DocSearchError):
    """OCR of a page failed."""


class OcrUnavailableError(OcrError):
    """Tesseract or its language data is missing, so no page can be OCR'd."""


class OcrRegistryError(DocSearchError):
    """An OCR engine is invalid for the registry (bad name or missing method) or unknown."""


@dataclass(frozen=True)
class OcrSettings:
    """How one page is OCR'd.

    Attributes:
        languages: Tesseract language string such as ``"vie+eng"``.
        dpi: Resolution at which the page is rendered for OCR.
        tessdata_dir: Folder with the ``*.traineddata`` files; ``None`` uses TESSDATA_PREFIX.
        want_pdf_page: Also return a searchable one-page PDF of the page. This costs a second
            OCR pass on the page (PyMuPDF's pdfocr_tobytes runs its own Tesseract pass).
        psm: Tesseract page-segmentation mode; ``None`` means Tesseract's default (3).
            Engines that do not run Tesseract ignore it.
        tesseract_exe: Path of ``tesseract.exe``; ``None`` searches PATH and the default install.
            Engines that do not run the program ignore it.
    """

    languages: str = DEFAULT_LANGUAGES
    dpi: int = DEFAULT_DPI
    tessdata_dir: Path | None = None
    want_pdf_page: bool = False
    psm: int | None = None
    tesseract_exe: Path | None = None


@dataclass(frozen=True)
class OcrResult:
    """The outcome of OCR on one page.

    Attributes:
        text: Recognised text of the page.
        mean_confidence: Mean word confidence 0-100, or ``None`` when the engine cannot measure it.
        pdf_page_bytes: A searchable one-page PDF, or ``None`` when it was not requested.
    """

    text: str
    mean_confidence: float | None
    pdf_page_bytes: bytes | None


class OcrEngine(Protocol):
    """An OCR plugin. Implementations live in ``ocr/<engine>.py``.

    Attributes:
        name: Registry key of the engine, unique and non-empty.
    """

    name: str

    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult:
        """OCR page ``page_no`` (1-based) of ``pdf``. Never writes to ``pdf``."""
        ...


@runtime_checkable
class WordBoxEngine(Protocol):
    """An OCR engine that can also say where each word is on the page (M5-T04).

    The preview asks for word boxes of one scanned page on demand; nothing is stored. An engine
    without this method cannot highlight words on a scanned page.
    """

    def ocr_words(self, pdf: Path, page_no: int, settings: OcrSettings) -> tuple[WordBox, ...]:
        """Words of page ``page_no`` (1-based) of ``pdf`` with their rectangles in points.

        The points are in the page's own space (``page.rect``). Never writes to ``pdf``.
        """
        ...


def language_string(packs: Sequence[LanguagePack]) -> str:
    """Tesseract language string for the packs: their codes joined by ``+``, in order, once each."""
    codes: list[str] = []
    for pack in packs:
        if pack.tesseract_code not in codes:
            codes.append(pack.tesseract_code)
    if not codes:
        raise OcrError("no OCR language is enabled")
    return "+".join(codes)


def check_language_data(tessdata: Path, languages: str) -> None:
    """Check that every language of ``languages`` has its data file in ``tessdata``.

    Raises ``OcrUnavailableError`` naming the first missing code and ``OcrError`` for an empty
    code in the language string. Shared by all engines; no engine repeats this check.
    """
    for code in languages.split(LANGUAGE_SEPARATOR):
        if not code:
            raise OcrError("OCR language string has an empty code")
        if not (tessdata / f"{code}{TRAINED_DATA_SUFFIX}").is_file():
            raise OcrUnavailableError(f"OCR language data for {code!r} is missing")


def find_tesseract_exe(explicit: Path | None) -> Path:
    """The Tesseract program: the configured path, else PATH, else the default install folder.

    A configured path that is not a file is an error; it is not replaced by another install.
    Shared by the direct engine and the OCR preprocessing (auto-rotate); no caller repeats it.
    """
    if explicit is not None:
        if explicit.is_file():
            return explicit
        raise OcrUnavailableError("the configured Tesseract program was not found")
    bundled = bundled_tesseract_exe()
    if bundled is not None and bundled.is_file():
        return bundled
    found = shutil.which(TESSERACT_EXECUTABLE_NAME)
    if found is not None:
        return Path(found)
    if DEFAULT_TESSERACT_EXECUTABLE.is_file():
        return DEFAULT_TESSERACT_EXECUTABLE
    raise OcrUnavailableError("Tesseract is not installed")


def bundled_tesseract_exe() -> Path | None:
    """The Tesseract program shipped in a packaged build; ``None`` when not frozen."""
    if not is_frozen():
        return None
    return resource_dir() / TESSERACT_DIR_NAME / f"{TESSERACT_EXECUTABLE_NAME}.exe"


def default_tessdata_dir(model: str) -> Path | None:
    """The bundled language folder of ``model`` (``fast``/``best``) in a packaged build.

    ``None`` when the app is not packaged, or when ``TESSDATA_PREFIX`` is set (the variable
    always overrides the bundled data). The caller passes the result as ``tessdata_dir``.
    """
    if not is_frozen() or os.environ.get(TESSDATA_ENV, "").strip():
        return None
    return resource_dir() / TESSDATA_DIR_NAME / model


def osd_tessdata_args() -> tuple[str, ...]:
    """``--tessdata-dir`` arguments for orientation checks in a packaged build, else none."""
    folder = default_tessdata_dir(OSD_TESSDATA_MODEL)
    return () if folder is None else ("--tessdata-dir", str(folder))


def check_engine(engine: OcrEngine) -> None:
    """Raise ``OcrRegistryError`` when an engine does not satisfy the protocol."""
    name = getattr(engine, "name", None)
    if not isinstance(name, str) or not name.strip():
        raise OcrRegistryError("OCR engine name must be a non-empty string")
    if not callable(getattr(engine, "ocr_page", None)):
        raise OcrRegistryError("OCR engine has no callable ocr_page")


class OcrEngineRegistry:
    """OCR engines by name. Names are unique."""

    def __init__(self, engines: Iterable[OcrEngine] = ()) -> None:
        self._by_name: dict[str, OcrEngine] = {}
        for engine in engines:
            self.register(engine)

    def register(self, engine: OcrEngine) -> None:
        """Add an engine. Raises ``OcrRegistryError`` if it is invalid or its name is taken."""
        check_engine(engine)
        if engine.name in self._by_name:
            raise OcrRegistryError(f"OCR engine {engine.name!r} is registered twice")
        self._by_name[engine.name] = engine

    def names(self) -> tuple[str, ...]:
        """Registered engine names in registration order."""
        return tuple(self._by_name)

    def get(self, name: str) -> OcrEngine:
        """Return the engine with this name. Raises ``OcrRegistryError`` when unknown."""
        try:
            return self._by_name[name]
        except KeyError:
            raise OcrRegistryError(f"unknown OCR engine {name!r}") from None
