# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Integration tests for the survey service (M1-T07) on a tree of known composition.

Expected composition of the tree built by ``_build_tree``:

- ``set_a/``: 6 text PDFs (TEXT pages only, page counts from their truth sidecars).
- ``scans/office_scan/``: 3 scanned PDFs (SCANNED pages only).
- ``mixed/mixed_page.pdf``: 1 PDF with one MIXED page.
- ``locked/encrypted.pdf``: encrypted -> ENCRYPTED.
- ``broken/truncated.pdf``: half of a text PDF -> CORRUPT.
- ``broken/empty.pdf``: 0 bytes -> EMPTY_FILE.
- ``broken/html_as_pdf.pdf``: HTML bytes with a .pdf name -> FAKE_EXTENSION.
- ``office/``: 2 minimal DOCX and 1 minimal DOC, plus ``~$temp.docx`` (ignored).
- ``skip_me/``: one PDF in an excluded folder (ignored).
"""

from __future__ import annotations

import io
import zipfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

import pymupdf
import pytest
from PIL import Image

from docsearch.common.errors import CorruptFileError, FileLockedError, RootOfflineError
from docsearch.config.settings import ClassifySettings, Settings
from docsearch.domain.enums import FailureReason, FileKind, PageKind
from docsearch.extractors.pdf_classify import ClassifiedPage, PageClassification
from docsearch.scanning.sniff import SniffResult
from docsearch.scanning.walker import WalkEntry, Walker, WalkError, WalkEvent
from docsearch.services.survey import (
    TOP_N,
    FileFact,
    SurveyReport,
    SurveyService,
)
from docsearch_testkit.einvoice_gen import generate_einvoices
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import read_truth

SET_A_COUNT = 6
SCAN_SOURCE_COUNT = 3
SKIP_FOLDER = "skip_me"
WORKERS = 2
LONG_TEXT = "The quick brown fox jumps over the lazy dog. " * 3
PAGE_WIDTH = 595.0
PAGE_HEIGHT = 842.0


@dataclass(frozen=True, slots=True)
class _Tree:
    """The built tree and what a correct survey must report for it."""

    root: Path
    settings: Settings
    ok_files: tuple[Path, ...]
    failed_files: tuple[Path, ...]
    pages_by_pdf: dict[Path, int]
    text_pages: int
    scanned_pages: int
    mixed_pages: int


def _image_png() -> bytes:
    buffer = io.BytesIO()
    Image.new("L", (200, 200), 128).save(buffer, "PNG")
    return buffer.getvalue()


def _write_mixed_pdf(path: Path) -> None:
    """One page with a visible text layer and an image over its lower half."""
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    page = doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT)
    page.insert_textbox(pymupdf.Rect(50, 50, 545, 300), LONG_TEXT, fontname="helv", fontsize=11)
    page.insert_image(pymupdf.Rect(0, 420, PAGE_WIDTH, PAGE_HEIGHT), stream=_image_png())
    doc.save(str(path))
    doc.close()


def _write_encrypted_pdf(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = pymupdf.open()
    doc.new_page(width=PAGE_WIDTH, height=PAGE_HEIGHT).insert_text((50, 80), LONG_TEXT)
    doc.save(
        str(path),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        owner_pw="test-owner",
        user_pw="test-user",
    )
    doc.close()


def _write_zip(path: Path, members: dict[str, str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as archive:
        for name, text in members.items():
            archive.writestr(name, text)


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _pdf_pages(paths: Sequence[Path]) -> dict[Path, int]:
    return {path: len(read_truth(path).units) for path in paths}


def _build_tree(base: Path) -> _Tree:
    root = base / "tree"
    set_a_dir = root / "set_a"
    set_a = generate_set_a(set_a_dir, count=SET_A_COUNT)
    scan_source = base / "scan_source"
    generate_set_a(scan_source, count=SCAN_SOURCE_COUNT)
    scans = sorted(
        generate_scans(scan_source, root / "scans", ["office_scan"]),
        key=lambda path: path.as_posix(),
    )
    mixed = root / "mixed" / "mixed_page.pdf"
    _write_mixed_pdf(mixed)
    _write_encrypted_pdf(root / "locked" / "encrypted.pdf")
    truncated = root / "broken" / "truncated.pdf"
    whole = set_a[0].read_bytes()
    _write_bytes(truncated, whole[: len(whole) // 2])
    _write_bytes(root / "broken" / "empty.pdf", b"")
    _write_bytes(root / "broken" / "html_as_pdf.pdf", b"<html><body>not a pdf</body></html>")
    _write_zip(root / "office" / "memo.docx", {"word/document.xml": "<w:document/>"})
    _write_zip(root / "office" / "letter.docx", {"word/document.xml": "<w:document/>"})
    _write_bytes(root / "office" / "legacy.doc", bytes.fromhex("D0CF11E0A1B11AE1") + b"\0" * 64)
    _write_bytes(root / "office" / "~$temp.docx", b"owner file")
    _write_bytes(root / SKIP_FOLDER / "ignored.pdf", whole)

    pages = _pdf_pages([*set_a, *scans])
    pages[mixed] = 1
    ok_office = (root / "office" / "letter.docx", root / "office" / "memo.docx")
    ok_files = (*set_a, *scans, mixed, *ok_office, root / "office" / "legacy.doc")
    failed_files = (
        root / "locked" / "encrypted.pdf",
        truncated,
        root / "broken" / "empty.pdf",
        root / "broken" / "html_as_pdf.pdf",
    )
    settings = Settings(roots=(root,), excluded_folders=(*Settings().excluded_folders, SKIP_FOLDER))
    return _Tree(
        root=root,
        settings=settings,
        ok_files=ok_files,
        failed_files=failed_files,
        pages_by_pdf=pages,
        text_pages=sum(_pdf_pages(set_a).values()),
        scanned_pages=sum(_pdf_pages(scans).values()),
        mixed_pages=1,
    )


@pytest.fixture(scope="module")
def tree(tmp_path_factory: pytest.TempPathFactory) -> _Tree:
    return _build_tree(tmp_path_factory.mktemp("survey"))


def _run(tree_: _Tree, roots: Sequence[Path] | None = None) -> tuple[SurveyReport, list[int]]:
    service = SurveyService(tree_.settings, Walker.from_settings(tree_.settings), sec_per_page=6.0)
    calls: list[int] = []
    report = service.run(roots, progress=lambda event: calls.append(event.files_seen))
    return report, calls


def _size(path: Path) -> int:
    return path.stat().st_size


def test_counts_match_known_composition(tree: _Tree) -> None:
    report, _calls = _run(tree)

    assert report.files_seen == len(tree.ok_files) + len(tree.failed_files) == 17
    assert report.files_ok == 13
    assert report.files_failed == 4
    assert report.walk_errors == 0
    assert dict(report.files_by_kind) == {"pdf": 14, "docx": 2, "doc": 1}
    assert dict(report.failures) == {
        "encrypted": 1,
        "corrupt": 1,
        "empty_file": 1,
        "fake_extension": 1,
    }
    assert report.total_bytes == sum(_size(p) for p in (*tree.ok_files, *tree.failed_files))


def test_page_counts_by_kind(tree: _Tree) -> None:
    report, _calls = _run(tree)

    assert report.pdf_pages == tree.text_pages + tree.scanned_pages + tree.mixed_pages
    assert report.pages_text == tree.text_pages
    assert report.pages_scanned == tree.scanned_pages
    assert report.pages_mixed == 1
    assert report.pages_text + report.pages_scanned + report.pages_mixed == report.pdf_pages
    assert report.files_with_scanned_pages == SCAN_SOURCE_COUNT + 1
    assert report.legacy_font_files == 0
    assert report.reclassified_files == 0


def test_invariant_holds(tree: _Tree) -> None:
    report, _calls = _run(tree)

    assert report.files_seen + report.walk_errors == report.files_ok + report.files_failed
    assert report.files_failed == sum(report.failures.values())


def test_largest_files_are_top_n_by_size_descending(tree: _Tree) -> None:
    report, _calls = _run(tree)

    ranked = sorted(tree.ok_files, key=lambda p: (-_size(p), p.as_posix()))[:TOP_N]
    assert [fact.path for fact in report.largest_files] == ranked
    sizes = [fact.size for fact in report.largest_files]
    assert sizes == sorted(sizes, reverse=True)


def test_most_pages_files_lists_pdfs_by_page_count(tree: _Tree) -> None:
    report, _calls = _run(tree)

    ranked = sorted(tree.pages_by_pdf.items(), key=lambda item: (-item[1], item[0].as_posix()))
    expected = [FileFact(path, _size(path), pages) for path, pages in ranked[:TOP_N]]
    assert list(report.most_pages_files) == expected


def test_depth_and_longest_path(tree: _Tree) -> None:
    report, _calls = _run(tree)

    seen = (*tree.ok_files, *tree.failed_files)
    depths = [len(path.relative_to(tree.root).parts) for path in seen]
    assert report.deepest_depth == max(depths)
    assert report.deepest_path is not None
    assert len(report.deepest_path.relative_to(tree.root).parts) == report.deepest_depth
    assert report.longest_path_len == max(len(str(path)) for path in seen)


def test_ocr_estimate_uses_scanned_and_mixed_pages(tree: _Tree) -> None:
    report, _calls = _run(tree)

    expected = 6.0 * (tree.scanned_pages + tree.mixed_pages) / WORKERS
    assert report.ocr_seconds_estimate == pytest.approx(expected)


def test_progress_is_called_at_the_end(tree: _Tree) -> None:
    report, calls = _run(tree)

    assert calls == [report.files_seen]
    assert report.elapsed_seconds >= 0.0


def test_offline_root_is_reported_and_others_continue(tree: _Tree) -> None:
    missing = tree.root / "does-not-exist"
    baseline, _calls = _run(tree)

    report, _calls = _run(tree, roots=[tree.root, missing])

    assert report.offline_roots == (missing,)
    assert report.files_seen == baseline.files_seen
    assert report.files_ok == baseline.files_ok


# ----- fake collaborators: no disk access at all -------------------------------------

FAKE_ROOT = Path("fake_root")
FAKE_SEC_PER_PAGE = 10.0
FAKE_WORKERS = 2


class _FakeWalker(Walker):
    """Yields canned events for each root; offline roots raise like the real walker."""

    def __init__(self, events: Sequence[WalkEvent], offline: Sequence[Path] = ()) -> None:
        super().__init__(("*.pdf", "*.docx", "*.doc", "*.xlsx"))
        self._events = tuple(events)
        self._offline = frozenset(offline)

    def walk(self, roots: Iterable[Path]) -> Iterator[WalkEvent]:
        for root in roots:
            if root in self._offline:
                raise RootOfflineError("source folder is missing or not a folder", path=root)
            yield from self._events


def _sniffer_from(results: Mapping[Path, SniffResult | Exception]) -> Callable[[Path], SniffResult]:
    def sniff_fake(path: Path) -> SniffResult:
        value = results[path]
        if isinstance(value, Exception):
            raise value
        return value

    return sniff_fake


def _classifier_from(
    pages: Mapping[Path, Sequence[ClassifiedPage | Exception]], calls: list[Path]
) -> Callable[[Path, ClassifySettings], Iterator[ClassifiedPage]]:
    def classify_fake(path: Path, settings: ClassifySettings) -> Iterator[ClassifiedPage]:
        calls.append(path)
        for item in pages.get(path, ()):
            if isinstance(item, Exception):
                raise item
            yield item

    return classify_fake


def _page(number: int, kind: PageKind, font_names: tuple[str, ...] = ()) -> ClassifiedPage:
    classification = PageClassification(
        kind=kind, visible_chars=30, invisible_chars=0, image_coverage=0.5, font_names=font_names
    )
    return ClassifiedPage(number=number, classification=classification, text="fake page text")


def _entry(name: str, size: int) -> WalkEntry:
    return WalkEntry(FAKE_ROOT / name, size, 0)


def test_fake_collaborators_no_disk() -> None:
    a, b, c = _entry("a.pdf", 100), _entry("b.pdf", 200), _entry("c.docx", 300)
    d, e = _entry("d.xlsx", 400), _entry("e.pdf", 500)
    f, g = _entry("f.pdf", 600), _entry("g.pdf", 700)
    events: list[WalkEvent] = [
        a,
        b,
        c,
        d,
        e,
        f,
        g,
        WalkError(FAKE_ROOT / "x", FailureReason.PERMISSION_DENIED, "denied"),
    ]
    sniffs: dict[Path, SniffResult | Exception] = {
        a.path: SniffResult(FileKind.PDF),
        b.path: SniffResult(FileKind.UNKNOWN, FailureReason.ENCRYPTED),
        c.path: SniffResult(FileKind.DOCX, reclassified=True),
        d.path: SniffResult(FileKind.XLSX),
        e.path: FileLockedError("in use"),
        f.path: SniffResult(FileKind.PDF),
        g.path: SniffResult(FileKind.PDF),
    }
    calls: list[Path] = []
    pages: dict[Path, list[ClassifiedPage | Exception]] = {
        a.path: [_page(1, PageKind.TEXT), _page(2, PageKind.SCANNED)],
        f.path: [_page(1, PageKind.MIXED, font_names=("VnTime",))],
        g.path: [_page(1, PageKind.TEXT), CorruptFileError("damaged")],
    }
    service = SurveyService(
        Settings(roots=(FAKE_ROOT,)),
        _FakeWalker(events),
        sniffer=_sniffer_from(sniffs),
        classifier=_classifier_from(pages, calls),
        sec_per_page=FAKE_SEC_PER_PAGE,
    )

    report = service.run()

    assert calls == [a.path, f.path, g.path]
    assert report.files_seen == 6
    assert report.walk_errors == 1
    assert report.files_ok == 3
    assert report.files_failed == 4
    assert report.files_seen + report.walk_errors == report.files_ok + report.files_failed
    assert dict(report.files_by_kind) == {"pdf": 5, "docx": 1}
    assert dict(report.failures) == {
        "encrypted": 1,
        "locked": 1,
        "corrupt": 1,
        "permission_denied": 1,
    }
    assert report.total_bytes == 100 + 200 + 300 + 500 + 600 + 700
    assert report.pdf_pages == 3
    assert (report.pages_text, report.pages_scanned, report.pages_mixed) == (1, 1, 1)
    assert report.files_with_scanned_pages == 2
    assert report.legacy_font_files == 1
    assert report.reclassified_files == 1
    assert report.ocr_seconds_estimate == pytest.approx(FAKE_SEC_PER_PAGE * 2 / FAKE_WORKERS)


def test_failing_file_contributes_no_pages() -> None:
    bad = _entry("bad.pdf", 10)
    sniffs: dict[Path, SniffResult | Exception] = {bad.path: SniffResult(FileKind.PDF)}
    pages: dict[Path, list[ClassifiedPage | Exception]] = {
        bad.path: [_page(1, PageKind.SCANNED), _page(2, PageKind.SCANNED), CorruptFileError("x")]
    }
    service = SurveyService(
        Settings(roots=(FAKE_ROOT,)),
        _FakeWalker([bad]),
        sniffer=_sniffer_from(sniffs),
        classifier=_classifier_from(pages, []),
    )

    report = service.run()

    assert report.pdf_pages == 0
    assert report.pages_scanned == 0
    assert report.files_with_scanned_pages == 0
    assert dict(report.failures) == {"corrupt": 1}
    assert report.files_ok == 0
    assert report.most_pages_files == ()


def test_progress_is_sent_every_hundred_files() -> None:
    events: list[WalkEvent] = [_entry(f"file_{index}.pdf", 1) for index in range(250)]
    sniffs: dict[Path, SniffResult | Exception] = {
        event.path: SniffResult(FileKind.PDF) for event in events if isinstance(event, WalkEntry)
    }
    service = SurveyService(
        Settings(roots=(FAKE_ROOT,)),
        _FakeWalker(events),
        sniffer=_sniffer_from(sniffs),
        classifier=_classifier_from({}, []),
    )
    seen: list[int] = []

    report = service.run(progress=lambda event: seen.append(event.files_seen))

    assert seen == [100, 200, 250]
    assert report.files_seen == 250
    assert len(report.largest_files) == TOP_N


def test_survey_counts_einvoice_and_other_xml(tmp_path: Path) -> None:
    """E-invoice XML is counted as ``einvoice``, other XML as ``other_xml`` (no page scan)."""
    generated = generate_einvoices(tmp_path / "einvoices", seed=13)
    settings = Settings(roots=(generated.root,), include_globs=("*.xml",))
    service = SurveyService(settings, Walker.from_settings(settings), sec_per_page=6.0)

    report = service.run()

    # The survey only sniffs (no XML parse), so a bad file whose head holds an invoice root
    # counts as "einvoice": 22 good/broken + 6 such bad files; the other 4 bad files
    # (entity bomb, deep nesting, huge, catalog) have no invoice root in their head.
    assert generated.count("good") + generated.count("broken") == 22
    assert report.files_by_kind["einvoice"] == 28
    assert report.files_by_kind["other_xml"] == 4
    assert sum(report.files_by_kind.values()) == len(generated.files)
    assert report.files_seen == report.files_ok + report.files_failed
    assert report.pdf_pages == 0
