"""Tests for the Extractor protocol registry: resolution by sniffed kind, errors, plugins."""

from __future__ import annotations

import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

import docsearch.extractors as extractors_pkg
from docsearch.common.errors import DocSearchError, ExtractionError, UnsupportedFileError
from docsearch.domain.enums import FileKind, TextSource
from docsearch.domain.models import ExtractedPage
from docsearch.extractors import ExtractorRegistry, ExtractorRegistryError, builtin_registry

VI_NAME_NFC = "Hợp đồng thuê nhà.pdf"
VI_NAME_NFD = unicodedata.normalize("NFD", VI_NAME_NFC)


class FakeExtractor:
    """A synthetic plugin: accepts ``.pdf`` names and yields two pages of fictional text."""

    kind: FileKind = FileKind.PDF
    unit_label: str = "page"

    def __init__(self, suffix: str = ".pdf", tag: str = "fake") -> None:
        self._suffix = suffix
        self._tag = tag
        self.seen_paths: list[Path] = []

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        self.seen_paths.append(path)
        return path.suffix.lower() == self._suffix

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        yield ExtractedPage(number=1, text=f"{self._tag} page one", source=TextSource.TEXT)
        yield ExtractedPage(number=2, text=f"{self._tag} page two", source=TextSource.TEXT)


class CountingExtractor(FakeExtractor):
    """Counts how many units were produced, to prove that iteration is lazy."""

    def __init__(self) -> None:
        super().__init__()
        self.produced = 0

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        for number in range(1, 1001):
            self.produced += 1
            yield ExtractedPage(number=number, text=f"unit {number}", source=TextSource.TEXT)


def _resolve_text(registry: ExtractorRegistry, path: Path, sniffed: FileKind) -> str:
    extractor = registry.resolve(path, sniffed)
    return " ".join(page.text or "" for page in extractor.iter_pages(path))


def test_fake_plugin_is_picked_up_from_sniffed_kind() -> None:
    fake = FakeExtractor()
    registry = ExtractorRegistry([fake])

    resolved = registry.resolve(Path("folder") / "report.pdf", FileKind.PDF)

    assert resolved is fake
    text = _resolve_text(registry, Path("folder") / "report.pdf", FileKind.PDF)

    assert text == "fake page one fake page two"


def test_resolution_uses_sniffed_kind_not_extension() -> None:
    registry = ExtractorRegistry([FakeExtractor()])

    with pytest.raises(UnsupportedFileError):
        registry.resolve(Path("scan.pdf"), FileKind.DOCX)


def test_unknown_kind_is_unsupported() -> None:
    registry = ExtractorRegistry([FakeExtractor()])

    with pytest.raises(UnsupportedFileError) as info:
        registry.resolve(Path("notes.bin"), FileKind.UNKNOWN)

    assert isinstance(info.value, ExtractionError)
    assert isinstance(info.value, DocSearchError)
    assert str(info.value.path) == "notes.bin"


def test_kind_without_extractor_is_unsupported() -> None:
    registry = ExtractorRegistry()

    with pytest.raises(UnsupportedFileError):
        registry.resolve(Path("sheet.xlsx"), FileKind.XLSX)


def test_extractor_that_rejects_the_path_is_unsupported() -> None:
    registry = ExtractorRegistry([FakeExtractor(suffix=".docx")])

    with pytest.raises(UnsupportedFileError):
        registry.resolve(Path("report.pdf"), FileKind.PDF)


def test_first_accepting_extractor_wins_for_the_same_kind() -> None:
    first = FakeExtractor(suffix=".pdf", tag="first")
    second = FakeExtractor(suffix=".pdf", tag="second")
    registry = ExtractorRegistry([first, second])

    assert registry.resolve(Path("a.pdf"), FileKind.PDF) is first


def test_later_extractor_is_used_when_earlier_one_declines() -> None:
    declines = FakeExtractor(suffix=".docx", tag="declines")
    accepts = FakeExtractor(suffix=".pdf", tag="accepts")
    registry = ExtractorRegistry([declines, accepts])

    assert registry.resolve(Path("a.pdf"), FileKind.PDF) is accepts


def test_registry_does_not_open_the_file() -> None:
    registry = ExtractorRegistry([FakeExtractor()])
    missing = Path("does-not-exist") / "missing.pdf"

    assert registry.resolve(missing, FileKind.PDF).kind is FileKind.PDF


def test_vietnamese_nfd_path_is_passed_unchanged() -> None:
    fake = FakeExtractor()
    registry = ExtractorRegistry([fake])
    path = Path("Hồ sơ") / VI_NAME_NFD

    registry.resolve(path, FileKind.PDF)

    assert fake.seen_paths == [path]
    assert fake.seen_paths[0].name == VI_NAME_NFD


def test_iteration_is_lazy_one_unit_at_a_time() -> None:
    counting = CountingExtractor()
    registry = ExtractorRegistry([counting])

    pages = registry.resolve(Path("big.pdf"), FileKind.PDF).iter_pages(Path("big.pdf"))
    first = next(pages)

    assert first.number == 1
    assert counting.produced == 1


def test_kinds_lists_each_kind_once_even_with_several_extractors() -> None:
    registry = ExtractorRegistry([FakeExtractor(), FakeExtractor(suffix=".pdf", tag="second")])

    assert registry.kinds() == (FileKind.PDF,)


def test_registries_do_not_share_state() -> None:
    ExtractorRegistry([FakeExtractor()])
    empty = ExtractorRegistry()

    with pytest.raises(UnsupportedFileError):
        empty.resolve(Path("a.pdf"), FileKind.PDF)


class _NoKind:
    unit_label = "page"

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        return True

    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]:
        yield from ()


class _UnknownKind(_NoKind):
    kind = FileKind.UNKNOWN


class _BadLabel(_NoKind):
    kind = FileKind.PDF
    unit_label = "paragraph"


class _NoIterPages:
    kind = FileKind.PDF
    unit_label = "page"

    def can_handle(self, path: Path, sniffed: FileKind) -> bool:
        return True


@pytest.mark.parametrize(
    "bad",
    [_UnknownKind(), _BadLabel(), _NoIterPages(), _NoKind()],
    ids=["unknown-kind", "bad-label", "no-iter-pages", "no-kind"],
)
def test_invalid_extractor_is_rejected(bad: Any) -> None:
    registry = ExtractorRegistry()

    with pytest.raises(ExtractorRegistryError):
        registry.register(bad)

    assert registry.kinds() == ()


def test_builtin_registry_picks_up_a_plugin_without_core_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake = FakeExtractor()
    monkeypatch.setattr(extractors_pkg, "builtin_extractors", lambda: (fake,))

    registry = builtin_registry()

    assert registry.resolve(Path("plugin.pdf"), FileKind.PDF) is fake


def test_builtin_registry_holds_pdf_docx_and_doc_until_other_file_types_are_added() -> None:
    registry = builtin_registry()

    assert registry.kinds() == (FileKind.PDF, FileKind.DOCX, FileKind.DOC)
    with pytest.raises(UnsupportedFileError):
        registry.resolve(Path("sheet.xlsx"), FileKind.XLSX)
