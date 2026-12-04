"""Legacy ``.doc`` extractor through LibreOffice (M4-T03).

The fake-converter tests need no LibreOffice: the fake copies a generated ``.docx`` to the target,
so the same truth checks as the DOCX tests apply. The real-``soffice`` test is marked ``windows``
and skipped when ``soffice.exe`` is not installed (it is not installed on the dev PC, so that
test is skipped there and the real path is not verified on this machine).
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from docsearch.common.errors import CorruptFileError, UnsupportedFileError
from docsearch.domain.enums import FileKind
from docsearch.extractors import ExtractorRegistry
from docsearch.extractors.doc_libreoffice import DocLibreOfficeExtractor
from docsearch.platform.libreoffice import LibreOfficeConverter, find_soffice
from docsearch.platform.office_convert import ConversionError
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.truth import iter_truth, normalize_for_compare, read_truth

SET_COUNT = 6
OLE_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")
PROGRAM = Path("C:/fake/LibreOffice/program/soffice.exe")
LEGACY_BYTES = OLE_MAGIC + bytes(504)


class FakeLibreOffice(LibreOfficeConverter):
    """Converter that copies a ready ``.docx`` (chosen by the legacy file name) to the target."""

    def __init__(self, sources: dict[str, Path], *, available: bool = True) -> None:
        super().__init__(locate=lambda: PROGRAM if available else None)
        self._sources = sources
        self.targets: list[Path] = []

    def convert_to_docx(self, source: Path, target: Path) -> None:
        self.targets.append(target)
        shutil.copyfile(self._sources[source.name], target)


class FailingLibreOffice(LibreOfficeConverter):
    """Converter whose conversion always fails, as a damaged file would."""

    def __init__(self) -> None:
        super().__init__(locate=lambda: PROGRAM)

    def convert_to_docx(self, source: Path, target: Path) -> None:
        raise ConversionError("LibreOffice could not convert the file", path=source)


def _collapsed(text: str) -> str:
    return " ".join(normalize_for_compare(text).split())


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Path:
    root = tmp_path_factory.mktemp("lo_set") / "set"
    generate_docx_set(root, count=SET_COUNT, seed=1)
    return root


def _legacy_sources(generated_root: Path, folder: Path) -> dict[str, Path]:
    """One fake ``.doc`` per generated ``.docx``; returns legacy name → docx path."""
    folder.mkdir(parents=True, exist_ok=True)
    mapping: dict[str, Path] = {}
    for doc, _truth in iter_truth(generated_root):
        legacy = folder / f"{doc.stem}.doc"
        legacy.write_bytes(LEGACY_BYTES)
        mapping[legacy.name] = doc
    return mapping


# --- Fake-converter tests --------------------------------------------------------------------


def test_text_matches_truth_through_the_fake_converter(generated: Path, tmp_path: Path) -> None:
    legacy_dir = tmp_path / "legacy"
    mapping = _legacy_sources(generated, legacy_dir)
    extractor = DocLibreOfficeExtractor(FakeLibreOffice(mapping))
    mismatches: list[str] = []
    units = 0
    for doc, truth in iter_truth(generated):
        legacy = legacy_dir / f"{doc.stem}.doc"
        pages = list(extractor.iter_pages(legacy))
        assert [page.number for page in pages] == [unit.number for unit in truth.units]
        for page, unit in zip(pages, truth.units, strict=True):
            units += 1
            if _collapsed(page.text or "") != _collapsed(unit.text):
                mismatches.append(f"{doc.name} unit {unit.number}")
    assert mismatches == []
    assert units == 10


def test_can_handle_needs_doc_kind_and_libreoffice(tmp_path: Path) -> None:
    path = tmp_path / "old.doc"

    assert DocLibreOfficeExtractor(FakeLibreOffice({})).can_handle(path, FileKind.DOC) is True
    assert DocLibreOfficeExtractor(FakeLibreOffice({})).can_handle(path, FileKind.DOCX) is False
    missing = FakeLibreOffice({}, available=False)
    assert DocLibreOfficeExtractor(missing).can_handle(path, FileKind.DOC) is False


def test_without_libreoffice_the_doc_kind_is_unsupported(tmp_path: Path) -> None:
    registry = ExtractorRegistry([DocLibreOfficeExtractor(FakeLibreOffice({}, available=False))])
    legacy = tmp_path / "old.doc"
    legacy.write_bytes(LEGACY_BYTES)

    with pytest.raises(UnsupportedFileError):
        registry.resolve(legacy, FileKind.DOC)


def test_conversion_error_maps_to_corrupt(tmp_path: Path) -> None:
    legacy = tmp_path / "broken.doc"
    legacy.write_bytes(LEGACY_BYTES)

    with pytest.raises(CorruptFileError) as info:
        list(DocLibreOfficeExtractor(FailingLibreOffice()).iter_pages(legacy))

    assert info.value.path == legacy
    assert info.value.message == "DOC cannot be read"


def test_temp_copy_is_removed_when_generator_is_closed_early(
    generated: Path, tmp_path: Path
) -> None:
    mapping = _legacy_sources(generated, tmp_path / "legacy")
    legacy = tmp_path / "legacy" / next(iter(mapping))
    converter = FakeLibreOffice(mapping)
    pages = DocLibreOfficeExtractor(converter).iter_pages(legacy)

    first = next(pages)
    assert first.number == 1
    pages.close()

    assert not converter.targets[0].exists()
    assert not converter.targets[0].parent.exists()


# --- Real soffice (skipped when LibreOffice is not installed) --------------------------------


@pytest.mark.windows
@pytest.mark.skipif(
    not LibreOfficeConverter().is_available(), reason="LibreOffice is not installed"
)
def test_real_soffice_reads_a_doc_file(tmp_path: Path) -> None:
    """A ``.doc`` written by LibreOffice itself (no Word needed) is read back to the truth."""
    generated_docx = generate_docx_set(tmp_path / "gen", count=1, seed=5)[0]
    truth = read_truth(generated_docx)
    program = find_soffice()
    assert program is not None
    outdir = tmp_path / "doc"
    outdir.mkdir()
    subprocess.run(
        [
            str(program),
            "--headless",
            "--convert-to",
            "doc",
            "--outdir",
            str(outdir),
            str(generated_docx),
        ],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=180,
        check=True,
    )
    legacy = outdir / f"{generated_docx.stem}.doc"

    pages = list(DocLibreOfficeExtractor().iter_pages(legacy))

    assert len(pages) >= 1
    assert _collapsed("\n".join(p.text or "" for p in pages)) == _collapsed(
        "\n".join(unit.text for unit in truth.units)
    )
