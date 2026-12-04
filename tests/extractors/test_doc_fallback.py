"""Fallback chain for ``.doc``: Word first, then LibreOffice (M4-T03).

Both converters are fakes: the Word fake fails or copies a generated ``.docx``, the LibreOffice
fake copies a generated ``.docx`` too. No Word or LibreOffice process is started.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import pytest

from docsearch.common.errors import CorruptFileError, EncryptedFileError, UnsupportedFileError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import ExtractorRegistry, builtin_extractors
from docsearch.extractors.doc_fallback import FallbackDocExtractor
from docsearch.extractors.doc_word_com import DocWordComExtractor
from docsearch.platform.libreoffice import LibreOfficeConverter
from docsearch.platform.office_convert import ConversionError
from docsearch.platform.word_com import WordConverter
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.truth import normalize_for_compare, read_truth

LEGACY_BYTES = bytes.fromhex("D0CF11E0A1B11AE1") + bytes(504)
PROGRAM = "C:/fake/LibreOffice/program/soffice.exe"


class FakeWord(WordConverter):
    """Word fake: copies ``source_docx``, or fails with ``error``."""

    def __init__(
        self,
        *,
        available: bool = True,
        source_docx: Path | None = None,
        error: BaseException | None = None,
    ) -> None:
        super().__init__(available=lambda: available)
        self._source_docx = source_docx
        self._error = error
        self.calls = 0

    def convert_to_docx(self, source: Path, target: Path) -> None:
        self.calls += 1
        if self._error is not None:
            raise self._error
        assert self._source_docx is not None
        shutil.copyfile(self._source_docx, target)


class FakeLibreOffice(LibreOfficeConverter):
    """LibreOffice fake: copies ``source_docx``, or fails when ``fail`` is set."""

    def __init__(
        self,
        *,
        available: bool = True,
        source_docx: Path | None = None,
        fail: bool = False,
    ) -> None:
        super().__init__(locate=lambda: Path(PROGRAM) if available else None)
        self._source_docx = source_docx
        self._fail = fail
        self.calls = 0

    def convert_to_docx(self, source: Path, target: Path) -> None:
        self.calls += 1
        if self._fail:
            raise ConversionError("LibreOffice could not convert the file", path=source)
        assert self._source_docx is not None
        shutil.copyfile(self._source_docx, target)


def _legacy(tmp_path: Path) -> Path:
    legacy = tmp_path / "old.doc"
    legacy.write_bytes(LEGACY_BYTES)
    return legacy


def _collapsed(text: str) -> str:
    return " ".join(normalize_for_compare(text).split())


def _generated(tmp_path: Path) -> Path:
    return generate_docx_set(tmp_path / "gen", count=1, seed=7)[0]


def _assert_units_match(pages: list[ExtractedPage], docx: Path) -> None:
    truth = read_truth(docx)
    assert [page.number for page in pages] == [unit.number for unit in truth.units]
    assert _collapsed("\n".join(page.text or "" for page in pages)) == _collapsed(
        "\n".join(unit.text for unit in truth.units)
    )


def test_word_failure_falls_back_to_libreoffice(tmp_path: Path) -> None:
    docx = _generated(tmp_path)
    word = FakeWord(error=ConversionError("Word could not convert the file"))
    libre = FakeLibreOffice(source_docx=docx)
    extractor = FallbackDocExtractor(word, libre)

    pages = list(extractor.iter_pages(_legacy(tmp_path)))

    assert word.calls == 1
    assert libre.calls == 1
    _assert_units_match(pages, docx)


def test_word_success_never_starts_libreoffice(tmp_path: Path) -> None:
    docx = _generated(tmp_path)
    word = FakeWord(source_docx=docx)
    libre = FakeLibreOffice(source_docx=docx)

    pages = list(FallbackDocExtractor(word, libre).iter_pages(_legacy(tmp_path)))

    assert libre.calls == 0
    _assert_units_match(pages, docx)


def test_without_word_libreoffice_reads_the_file(tmp_path: Path) -> None:
    docx = _generated(tmp_path)
    word = FakeWord(available=False)
    libre = FakeLibreOffice(source_docx=docx)

    pages = list(FallbackDocExtractor(word, libre).iter_pages(_legacy(tmp_path)))

    assert word.calls == 0
    _assert_units_match(pages, docx)


def test_failure_after_a_unit_is_not_retried(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def word_yields_then_fails(self: DocWordComExtractor, path: Path) -> Iterator[ExtractedPage]:
        yield ExtractedPage(
            number=1,
            text="first unit",
            source=TextSource.TEXT,
            needs_ocr=False,
            legacy_font=False,
        )
        raise CorruptFileError("DOC cannot be read", path=path)

    monkeypatch.setattr(DocWordComExtractor, "iter_pages", word_yields_then_fails)
    libre = FakeLibreOffice(source_docx=_generated(tmp_path))
    extractor = FallbackDocExtractor(FakeWord(), libre)
    yielded: list[ExtractedPage] = []

    with pytest.raises(CorruptFileError):
        for page in extractor.iter_pages(_legacy(tmp_path)):
            yielded.append(page)

    assert [page.number for page in yielded] == [1]
    assert libre.calls == 0


def test_both_failing_raises_the_libreoffice_error(tmp_path: Path) -> None:
    legacy = _legacy(tmp_path)
    word = FakeWord(error=ConversionError("Word could not convert the file"))
    extractor = FallbackDocExtractor(word, FakeLibreOffice(fail=True))

    with pytest.raises(CorruptFileError) as info:
        list(extractor.iter_pages(legacy))

    assert info.value.message == "DOC cannot be read"
    assert info.value.path == legacy


def test_encrypted_file_is_not_retried(tmp_path: Path) -> None:
    word = FakeWord(error=EncryptedFileError("file is password-protected"))
    libre = FakeLibreOffice(source_docx=_generated(tmp_path))

    with pytest.raises(EncryptedFileError):
        list(FallbackDocExtractor(word, libre).iter_pages(_legacy(tmp_path)))

    assert libre.calls == 0


def test_neither_installed_means_unsupported(tmp_path: Path) -> None:
    extractor = FallbackDocExtractor(FakeWord(available=False), FakeLibreOffice(available=False))
    legacy = _legacy(tmp_path)

    assert extractor.can_handle(legacy, FileKind.DOC) is False
    assert extractor.can_handle(legacy, FileKind.DOCX) is False
    with pytest.raises(UnsupportedFileError):
        ExtractorRegistry([extractor]).resolve(legacy, FileKind.DOC)
    with pytest.raises(UnsupportedFileError):
        list(extractor.iter_pages(legacy))


def test_libreoffice_alone_is_enough_to_accept_doc(tmp_path: Path) -> None:
    extractor = FallbackDocExtractor(FakeWord(available=False), FakeLibreOffice())

    assert extractor.can_handle(_legacy(tmp_path), FileKind.DOC) is True


def test_chain_keeps_the_word_extractor_type_and_is_registered() -> None:
    extractors = builtin_extractors()

    fallback = [e for e in extractors if isinstance(e, FallbackDocExtractor)]
    assert len(fallback) == 1
    assert isinstance(fallback[0], DocWordComExtractor)
    assert fallback[0].kind is FileKind.DOC
    assert fallback[0].unit_label == "section"
