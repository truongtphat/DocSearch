"""Word files are plugins only (M4-T05): core code is untouched and Word files index end to end.

The indexing and search services are used as in ``test_golden_text.py``: a folder is indexed by
the real ``IndexingService`` (default registry, so the Word plugins are registered by the
composition root) and searched through the real ``SearchService``. Every document is generated
here with synthetic text. Tests write only under ``tmp_path``.
"""

from __future__ import annotations

import ast
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileKind, FileState, RunKind
from docsearch.extractors import ExtractorRegistry
from docsearch.extractors.doc_fallback import FallbackDocExtractor
from docsearch.extractors.docx import DocxExtractor
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.migrate import open_migrated_index
from docsearch.platform.libreoffice import LibreOfficeConverter
from docsearch.platform.word_com import WordConverter
from docsearch.search.query import SearchMode
from docsearch.services.indexing import IndexingService
from docsearch_testkit.docx_gen import generate_docx_set
from docsearch_testkit.truth import read_truth
from tests.accuracy.test_golden_text import Harness, all_hits, build_harness
from tests.extractors.test_doc_word_com import _save_as_doc_with_word, needs_word
from tests.integration.indexing_support import failure_of, file_row

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPO_ROOT / "src" / "docsearch"
CORE_PACKAGES = ("services", "index", "search", "scanning")
WORD_MODULES = frozenset(
    {
        "docsearch.extractors.docx",
        "docsearch.extractors.docx_text",
        "docsearch.extractors.docx_legacy",
        "docsearch.extractors.doc_word_com",
        "docsearch.extractors.doc_libreoffice",
        "docsearch.extractors.doc_fallback",
    }
)
CORE_PATHS = ("src/docsearch/services/", "src/docsearch/index/", "src/docsearch/search/")
BASE_TAG = "M3-done"
END_TAG = "M4-done"  # the guard covers milestone M4 only; later milestones may change core code
SET_COUNT = 6
LEGACY_BYTES = bytes.fromhex("D0CF11E0A1B11AE1") + bytes(504)


def _imported_modules(source: str) -> set[str]:
    """Every module name a source file imports, including ``from pkg import name`` forms."""
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
            modules.update(f"{node.module}.{alias.name}" for alias in node.names)
    return modules


def _distinctive_phrase(text: str) -> str | None:
    """Four words of the longest line of a unit; ``None`` when the unit has under two words."""
    lines = [line for line in text.split("\n") if line.strip()]
    if not lines:
        return None
    words = re.findall(r"\w+", max(lines, key=len))
    if len(words) < 2:
        return None
    return " ".join(words[:4])


def _relative(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _index_with(root: Path, db: Path, registry: ExtractorRegistry) -> None:
    """Index ``root`` with an explicit registry (the composition root's job in production)."""
    service = IndexingService(
        Settings(roots=(root,)),
        connect=lambda: open_migrated_index(db),
        registry=registry,
    )
    service.run(RunKind.MANUAL)


def _git(*args: str) -> subprocess.CompletedProcess[str] | None:
    """Run git in the repository, or return ``None`` when git is not installed."""
    if shutil.which("git") is None:
        return None
    return subprocess.run(
        ["git", *args],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=60,
        check=False,
    )


@pytest.fixture(scope="module")
def docx_index(tmp_path_factory: pytest.TempPathFactory) -> tuple[Harness, Path]:
    """Generated .docx set indexed once for the module; returns the harness and the index path."""
    base = tmp_path_factory.mktemp("word-plugin")
    root = base / "docx_set"
    generate_docx_set(root, count=SET_COUNT, seed=1)
    db = base / "index.db"
    return build_harness(root, db, ()), db


# --- Core stays free of Word modules ---------------------------------------------------------


def test_core_packages_do_not_import_word_modules() -> None:
    sources = [
        path for package in CORE_PACKAGES for path in sorted((SOURCE_ROOT / package).rglob("*.py"))
    ]
    assert sources, "no core source files were found"

    offenders = [
        f"{path.relative_to(REPO_ROOT).as_posix()} imports {module}"
        for path in sources
        for module in sorted(_imported_modules(path.read_text(encoding="utf-8")))
        if module in WORD_MODULES
    ]

    assert offenders == []


def test_no_core_diff_for_word() -> None:
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    tag = _git("rev-parse", "-q", "--verify", f"refs/tags/{BASE_TAG}")
    if tag is None or tag.returncode != 0:
        pytest.skip(f"tag {BASE_TAG} is not available")

    end = _git("rev-parse", "-q", "--verify", f"refs/tags/{END_TAG}")
    if end is None or end.returncode != 0:
        pytest.skip(f"tag {END_TAG} is not available")

    diff = _git("diff", "--name-only", f"{BASE_TAG}..{END_TAG}")

    assert diff is not None and diff.returncode == 0, "git diff failed"
    changed = [line for line in diff.stdout.splitlines() if line.strip()]
    touched_core = [path for path in changed if path.startswith(CORE_PATHS)]
    assert touched_core == []


# --- Indexing and search end to end ----------------------------------------------------------


def test_docx_folder_is_indexed_and_searchable(docx_index: tuple[Harness, Path]) -> None:
    harness, db = docx_index
    root = harness.root
    docs = sorted(root.glob("*.docx"))
    expected_units = sum(len(read_truth(doc).units) for doc in docs)

    assert harness.completeness.total == SET_COUNT == len(docs)
    assert harness.completeness.indexed == SET_COUNT
    assert harness.completeness.failed == 0
    checked = 0
    for doc in docs:
        rel = _relative(doc, root)
        record = file_row(db, doc)
        assert record is not None and record.state is not FileState.FAILED, rel
        assert record.kind is FileKind.DOCX
        truth = read_truth(doc)
        assert record.state is FileState.COMPLETE, rel
        assert record.page_count == len(truth.units), rel
        for unit in truth.units:
            phrase = _distinctive_phrase(unit.text)
            assert phrase is not None, f"{rel}: unit {unit.number} has no searchable phrase"
            hits = all_hits(harness.service, phrase, SearchMode.NORMAL, None)
            found = {(_relative(Path(hit.file_path), root), hit.unit_number) for hit in hits}
            assert (rel, unit.number) in found, f"{rel}: unit {unit.number} not found"
            checked += 1
    assert checked == expected_units > 0


# --- Legacy .doc through Word ----------------------------------------------------------------


@pytest.mark.windows
@needs_word
def test_doc_file_is_indexed_when_word_is_available(tmp_path: Path) -> None:
    root = tmp_path / "source"
    docx = generate_docx_set(root, count=1, seed=1)[0]
    doc = docx.with_suffix(".doc")
    manifest = tmp_path / "save_list.txt"
    manifest.write_text(f"{docx.absolute()}\t{doc.absolute()}", encoding="utf-8-sig")
    _save_as_doc_with_word(manifest)
    assert doc.is_file()
    db = tmp_path / "index.db"

    harness = build_harness(root, db, ())

    record = file_row(db, doc)
    assert record is not None
    assert record.kind is FileKind.DOC
    assert record.state is FileState.COMPLETE
    phrase = _distinctive_phrase(read_truth(docx).units[0].text)
    assert phrase is not None
    hits = all_hits(harness.service, phrase, SearchMode.NORMAL, None)
    assert _relative(doc, root) in {_relative(Path(hit.file_path), root) for hit in hits}


def test_doc_without_any_converter_is_a_recorded_failure(tmp_path: Path) -> None:
    root = tmp_path / "source"
    docx = generate_docx_set(root, count=1, seed=1)[0]
    legacy = root / "legacy.doc"
    legacy.write_bytes(LEGACY_BYTES)
    no_word = WordConverter(available=lambda: False)
    no_libreoffice = LibreOfficeConverter(locate=lambda: None)
    registry = ExtractorRegistry(
        [
            PdfExtractor(),
            DocxExtractor(),
            FallbackDocExtractor(no_word, no_libreoffice),
        ]
    )
    db = tmp_path / "index.db"

    _index_with(root, db, registry)

    failed = file_row(db, legacy)
    assert failed is not None and failed.state is FileState.FAILED
    assert failure_of(db, legacy).reason is FailureReason.UNSUPPORTED
    indexed = file_row(db, docx)
    assert indexed is not None and indexed.state is FileState.COMPLETE
