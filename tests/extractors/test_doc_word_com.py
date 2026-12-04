"""Legacy ``.doc`` extractor through Microsoft Word (M4-T02).

The fake-converter tests need no Word. Tests marked ``windows`` run real Word, are skipped when
Word is not installed, and share one module-scoped set of ``.doc`` files. A test helper saves
the generated ``.docx`` files as ``.doc`` with Word in one batch (one Word start).
"""

from __future__ import annotations

import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pytest

from docsearch.common.errors import CorruptFileError, UnsupportedFileError
from docsearch.domain.enums import FileKind
from docsearch.extractors import ExtractorRegistry, builtin_registry
from docsearch.extractors.doc_word_com import DocWordComExtractor
from docsearch.platform.word_com import ConversionError, WordConverter, parse_pids
from docsearch.scanning.sniff import sniff
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.truth import normalize_for_compare, read_truth

SET_COUNT = 6
PLAIN, TABLE, TEXTBOX, HEADERS, SECTIONS, LONG = range(SET_COUNT)
WORD_RECIPES = (PLAIN, TABLE, HEADERS, SECTIONS)
NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WORD_INSTALLED = WordConverter().is_available()
needs_word = pytest.mark.skipif(not WORD_INSTALLED, reason="Microsoft Word is not installed")
OLE_MAGIC = bytes.fromhex("D0CF11E0A1B11AE1")
BATCH_SCRIPT = """param([Parameter(Mandatory = $true)][string]$List)
$ErrorActionPreference = 'Stop'
$word = New-Object -ComObject Word.Application
try {
    $word.Visible = $false
    $word.DisplayAlerts = 0
    foreach ($line in (Get-Content -LiteralPath $List -Encoding UTF8)) {
        $parts = $line.Split([char]9)
        $doc = $word.Documents.Open($parts[0], [ref]$false, [ref]$true, [ref]$false)
        $doc.SaveAs2($parts[1], 0)
        $doc.Close([ref]0)
    }
}
finally {
    $word.Quit([ref]0)
}
"""


class FakeConverter(WordConverter):
    """Converter that copies a ready ``.docx`` instead of starting Word."""

    def __init__(self, source_docx: Path | None = None, error: bool = False) -> None:
        super().__init__(available=lambda: True)
        self._source_docx = source_docx
        self._error = error
        self.targets: list[Path] = []

    def convert_to_docx(self, source: Path, target: Path) -> None:
        self.targets.append(target)
        if self._error:
            raise ConversionError("Word could not convert the file", path=source)
        assert self._source_docx is not None
        shutil.copyfile(self._source_docx, target)


@pytest.fixture(scope="module")
def word_files(tmp_path_factory: pytest.TempPathFactory) -> dict[int, tuple[Path, Path]]:
    """Map recipe index to ``(docx, doc)``: the generated .docx and its Word-saved .doc copy.

    The text-box recipe is not saved: Word refuses to open the generator's hand-built text-box
    package (it reports an open error), so only the four recipes that Word can open are used.
    """
    root = tmp_path_factory.mktemp("word_set")
    docx_paths = generate_docx_set(root, count=SET_COUNT, seed=1)
    pairs: dict[int, tuple[Path, Path]] = {}
    for index in WORD_RECIPES:
        docx = sorted(path for path in docx_paths if path.name.startswith(f"{index:02d}_"))[0]
        pairs[index] = (docx, docx.with_suffix(".doc"))
    manifest = root / "save_list.txt"
    lines = [f"{docx.absolute()}\t{doc.absolute()}" for docx, doc in pairs.values()]
    manifest.write_text("\n".join(lines), encoding="utf-8-sig")
    _save_as_doc_with_word(manifest)
    return pairs


def _save_as_doc_with_word(manifest: Path) -> None:
    script = manifest.with_name("save_doc.ps1")
    script.write_text(BATCH_SCRIPT, encoding="ascii")
    completed = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-NonInteractive",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(script),
            "-List",
            str(manifest),
        ],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=300,
        check=False,
    )
    assert completed.returncode == 0, "test helper could not save .doc files with Word"


def _word_pids() -> frozenset[int]:
    completed = subprocess.run(
        ["tasklist", "/FI", "IMAGENAME eq WINWORD.EXE", "/FO", "CSV", "/NH"],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=30,
        check=False,
    )
    return parse_pids(completed.stdout)


def _collapsed(text: str) -> str:
    return " ".join(normalize_for_compare(text).split())


def _units_text(path: Path) -> list[str]:
    return [page.text or "" for page in DocWordComExtractor().iter_pages(path)]


# --- Word-free tests -------------------------------------------------------------------------


def test_can_handle_needs_doc_kind_and_word() -> None:
    path = Path("old.doc")

    assert DocWordComExtractor(FakeConverter()).can_handle(path, FileKind.DOC) is True
    assert DocWordComExtractor(FakeConverter()).can_handle(path, FileKind.DOCX) is False
    not_installed = WordConverter(available=lambda: False)
    assert DocWordComExtractor(not_installed).can_handle(path, FileKind.DOC) is False


def test_without_word_the_doc_kind_is_unsupported(tmp_path: Path) -> None:
    unavailable = DocWordComExtractor(WordConverter(available=lambda: False))
    registry = ExtractorRegistry([unavailable])
    legacy = tmp_path / "old.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(504))

    with pytest.raises(UnsupportedFileError):
        registry.resolve(legacy, FileKind.DOC)


def test_conversion_error_maps_to_corrupt(tmp_path: Path) -> None:
    legacy = tmp_path / "broken.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(504))

    with pytest.raises(CorruptFileError) as info:
        list(DocWordComExtractor(FakeConverter(error=True)).iter_pages(legacy))

    assert info.value.path == legacy
    assert info.value.message == "DOC cannot be read"


def test_units_come_from_the_converted_copy(tmp_path: Path) -> None:
    generated = generate_docx_set(tmp_path / "gen", count=1, seed=3)[0]
    legacy = tmp_path / "legacy.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(504))
    converter = FakeConverter(source_docx=generated)

    pages = list(DocWordComExtractor(converter).iter_pages(legacy))

    assert [page.number for page in pages] == [unit.number for unit in read_truth(generated).units]
    assert converter.targets[0].name == "converted.docx"


def test_temp_copy_is_removed_when_generator_is_closed_early(tmp_path: Path) -> None:
    generated = generate_docx_set(tmp_path / "gen", count=1, seed=4)[0]
    legacy = tmp_path / "early.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(504))
    converter = FakeConverter(source_docx=generated)
    pages = DocWordComExtractor(converter).iter_pages(legacy)

    first = next(pages)
    assert first.number == 1
    pages.close()

    assert not converter.targets[0].exists()
    assert not converter.targets[0].parent.exists()


def test_sniffed_doc_bytes_are_routed_to_this_extractor(tmp_path: Path) -> None:
    legacy = tmp_path / "routed.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(504))
    registry = ExtractorRegistry([DocWordComExtractor(FakeConverter())])

    resolved = registry.resolve(legacy, sniff(legacy).kind)

    assert isinstance(resolved, DocWordComExtractor)


# --- Real Word tests -------------------------------------------------------------------------


@pytest.mark.windows
@needs_word
@pytest.mark.parametrize("index", [PLAIN, TABLE, SECTIONS], ids=["plain", "table", "sections"])
def test_word_text_matches_truth(word_files: dict[int, tuple[Path, Path]], index: int) -> None:
    docx, doc = word_files[index]
    truth = read_truth(docx)

    actual = _units_text(doc)

    assert _collapsed("\n".join(actual)) == _collapsed("\n".join(unit.text for unit in truth.units))
    assert len(actual) == len(truth.units)


@pytest.mark.windows
@needs_word
def test_headers_recipe_differs_only_by_parts_word_drops(
    word_files: dict[int, tuple[Path, Path]],
) -> None:
    """Word keeps a header, footer or footnote part only when the body refers to it.

    The generated package refers to none of its headers and footers and footnote 2 has no
    reference, so Word drops exactly those lines on save. Everything else must match.
    """
    docx, doc = word_files[HEADERS]
    truth = read_truth(docx)
    dropped = _word_drops(docx)
    expected = [
        line for unit in truth.units for line in unit.text.split("\n") if line not in dropped
    ]

    assert len(dropped) == 3
    assert _collapsed("\n".join(_units_text(doc))) == _collapsed("\n".join(expected))


def _word_drops(docx: Path) -> set[str]:
    """Text lines of the header, footer and unreferenced footnote parts of a generated file."""
    dropped: set[str] = set()
    with zipfile.ZipFile(docx) as archive:
        body = archive.read("word/document.xml").decode("utf-8")
        referenced = set(re.findall(r'footnoteReference w:id="(\d+)"', body))
        for name in archive.namelist():
            if name.startswith(("word/header", "word/footer")) and name.endswith(".xml"):
                dropped.update(_paragraph_texts(ET.fromstring(archive.read(name))))
        notes = ET.fromstring(archive.read("word/footnotes.xml"))
        for note in notes.iter(f"{{{NS_W}}}footnote"):
            if note.get(f"{{{NS_W}}}id") not in referenced:
                dropped.update(_paragraph_texts(note))
    return dropped


def _paragraph_texts(element: ET.Element) -> set[str]:
    texts = (
        "".join(t.text or "" for t in p.iter(f"{{{NS_W}}}t")) for p in element.iter(f"{{{NS_W}}}p")
    )
    return {text for text in texts if text}


@pytest.mark.windows
@needs_word
def test_hung_document_is_killed_after_timeout(
    word_files: dict[int, tuple[Path, Path]], tmp_path: Path
) -> None:
    _, doc = word_files[PLAIN]
    before = _word_pids()
    converter = WordConverter(timeout=0.01)

    with pytest.raises(ConversionError):
        converter.convert_to_docx(doc, tmp_path / "out.docx")

    assert _word_pids() - before == frozenset()


@pytest.mark.windows
@needs_word
def test_corrupt_doc_raises_corrupt(tmp_path: Path) -> None:
    legacy = tmp_path / "garbage.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(range(256)) * 4)
    before = _word_pids()

    with pytest.raises(CorruptFileError):
        list(DocWordComExtractor().iter_pages(legacy))

    assert _word_pids() - before == frozenset()


@pytest.mark.windows
@needs_word
def test_registry_prefers_word_com_for_doc(tmp_path: Path) -> None:
    legacy = tmp_path / "pref.doc"
    legacy.write_bytes(OLE_MAGIC + bytes(504))

    resolved = builtin_registry().resolve(legacy, FileKind.DOC)

    assert isinstance(resolved, DocWordComExtractor)
    assert resolved.unit_label == "section"
