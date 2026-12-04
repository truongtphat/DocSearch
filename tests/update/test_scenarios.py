# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Scenario tests for updating the index (M2-T12).

Each scenario changes a generated folder of synthetic PDFs, runs ``IndexingService`` on a real
SQLite index, and then checks two things: the database state (through the repositories) and
what ``SearchService`` finds. The extractor is a spy, so a test also proves whether OCR or text
extraction ran again. Documents are written here with fictional words only.
"""

from __future__ import annotations

import ctypes
import shutil
import sys
import unicodedata
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import pytest

from docsearch.common.errors import FileLockedError
from docsearch.common.hashing import hash_file
from docsearch.config.settings import Settings
from docsearch.domain.enums import FailureReason, FileState, RunKind
from docsearch.domain.models import FailureRecord, RunSummary
from docsearch.extractors.base import Extractor, ExtractorRegistry
from docsearch.extractors.pdf import PdfExtractor
from docsearch.index.bookkeeping import FailureRepository
from docsearch.index.migrate import open_migrated_index
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from tests.integration.indexing_support import (
    DAY,
    T0,
    Clock,
    ScriptedExtractor,
    bump_mtime,
    file_row,
    opened,
    page_texts,
    run_once,
    write_docx,
    write_pdf,
)

if sys.platform == "win32":
    import msvcrt

WINDOWS_ONLY = pytest.mark.skipif(
    sys.platform != "win32", reason="byte-range file locks are a Windows feature"
)


def note(marker: str) -> str:
    """One synthetic page line whose only distinctive word is ``marker`` (ASCII, no digits)."""
    return f"Ghi chu noi bo {marker} de kiem tra"


@dataclass
class Scene:
    """A generated source folder, its index file and a clock the test moves by hand."""

    root: Path
    db: Path
    clock: Clock

    def run(self, extractor: Extractor | None = None) -> RunSummary:
        return run_once(self.root, self.db, extractor=extractor, clock=self.clock)

    def found(self, text: str) -> set[Path]:
        """File paths of the hits the search service returns for ``text``."""
        service = SearchService(
            Settings(roots=(self.root,)), connect=lambda: open_migrated_index(self.db)
        )
        return {hit.file_path for hit in service.search(text).hits}


@pytest.fixture
def scene(tmp_path: Path) -> Scene:
    root = tmp_path / "source"
    root.mkdir()
    return Scene(root=root, db=tmp_path / "index.db", clock=Clock(T0))


_GENERIC_READ = 0x80000000
_OPEN_EXISTING = 3
_FILE_ATTRIBUTE_NORMAL = 0x80


def _require_windows() -> None:
    if sys.platform != "win32":
        raise RuntimeError("file locks in these tests are a Windows feature")


@contextmanager
def held_exclusively(path: Path) -> Iterator[None]:
    """Keep ``path`` open with no sharing, the way a program that locks its file does.

    Other programs (including the indexer) cannot open it while the block runs; the
    handle is only held, never written.
    """
    _require_windows()
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel32.CreateFileW
    create.restype = ctypes.c_void_p
    create.argtypes = [
        ctypes.c_wchar_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
        ctypes.c_void_p,
    ]
    handle = create(str(path), _GENERIC_READ, 0, None, _OPEN_EXISTING, _FILE_ATTRIBUTE_NORMAL, None)
    if handle is None or handle == ctypes.c_void_p(-1).value:
        raise OSError(ctypes.get_last_error(), "could not hold the test file")
    try:
        yield
    finally:
        kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel32.CloseHandle(handle)


@contextmanager
def byte_locked(path: Path) -> Iterator[None]:
    """Lock the whole file's bytes so reads through other handles fail (Windows lock)."""
    _require_windows()
    size = path.stat().st_size
    with path.open("rb") as handle:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, size)
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, size)


def failure_or_none(db: Path, path: Path) -> FailureRecord | None:
    with opened(db) as conn:
        return FailureRepository(conn).get(path)


def assert_reason(db: Path, path: Path, reason: FailureReason) -> None:
    failure = failure_or_none(db, path)
    assert failure is not None, f"no failure recorded for {path.name}"
    assert failure.reason is reason


# --- new, updated, touched, deleted -------------------------------------------------------


def test_new_file_is_extracted_once_and_found_by_search(scene: Scene) -> None:
    path = scene.root / "a.pdf"
    write_pdf(path, [note("kestrel")])
    spy = ScriptedExtractor()

    summary = scene.run(spy)

    assert (summary.new, summary.failed) == (1, 0)
    assert spy.calls == 1
    record = file_row(scene.db, path)
    assert record is not None and record.state is FileState.COMPLETE
    assert page_texts(scene.db, path) == [unicodedata.normalize("NFC", note("kestrel"))]
    assert scene.found("kestrel") == {path}


def test_updated_file_replaces_old_pages_in_search(scene: Scene) -> None:
    path = scene.root / "a.pdf"
    write_pdf(path, [note("quasar")])
    scene.run()
    write_pdf(path, [note("pulsar"), "Trang moi them vao"])
    spy = ScriptedExtractor()

    summary = scene.run(spy)

    assert (summary.changed, summary.new) == (1, 0)
    assert spy.calls == 1
    assert page_texts(scene.db, path) == [note("pulsar"), "Trang moi them vao"]
    assert scene.found("quasar") == set()
    assert scene.found("pulsar") == {path}


def test_touched_file_keeps_text_and_is_not_extracted(scene: Scene) -> None:
    path = scene.root / "a.pdf"
    write_pdf(path, [note("lumen")])
    scene.run()
    bump_mtime(path)
    spy = ScriptedExtractor()

    summary = scene.run(spy)

    assert (summary.touched, summary.changed, summary.new) == (1, 0, 0)
    assert spy.calls == 0
    record = file_row(scene.db, path)
    assert record is not None and record.mtime_ns == path.stat().st_mtime_ns
    assert record.state is FileState.COMPLETE
    assert scene.found("lumen") == {path}


def test_deleted_file_leaves_search_and_its_row(scene: Scene) -> None:
    path = scene.root / "a.pdf"
    write_pdf(path, [note("basalt")])
    scene.run()
    path.unlink()
    spy = ScriptedExtractor()

    summary = scene.run(spy)

    assert (summary.deleted, summary.failed) == (1, 0)
    assert spy.calls == 0
    assert file_row(scene.db, path) is None
    assert scene.found("basalt") == set()


# --- renamed and moved across folders -----------------------------------------------------


@pytest.mark.parametrize(
    ("old_parts", "new_parts"),
    [
        (("a.pdf",), ("renamed.pdf",)),
        (("Kho cu", "a.pdf"), ("Kho moi", "a.pdf")),
        (("a.pdf",), (unicodedata.normalize("NFD", "Hợp đồng cũ.pdf"),)),
    ],
    ids=["renamed", "moved-across-folders", "renamed-to-nfd-vietnamese"],
)
def test_renamed_or_moved_file_keeps_text_without_extraction(
    scene: Scene, old_parts: tuple[str, ...], new_parts: tuple[str, ...]
) -> None:
    old = scene.root.joinpath(*old_parts)
    new = scene.root.joinpath(*new_parts)
    write_pdf(old, [note("zephyr")])
    scene.run()
    new.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(old), str(new))
    spy = ScriptedExtractor()

    summary = scene.run(spy)

    assert (summary.moved, summary.new, summary.deleted) == (1, 0, 0)
    assert spy.calls == 0
    assert file_row(scene.db, old) is None
    record = file_row(scene.db, new)
    assert record is not None and record.state is FileState.COMPLETE
    assert page_texts(scene.db, new) == [note("zephyr")]
    assert scene.found("zephyr") == {new}


# --- moved out and back -------------------------------------------------------------------


def test_moved_out_and_back_within_30_days_is_not_extracted_again(
    scene: Scene, tmp_path: Path
) -> None:
    path = scene.root / "a.pdf"
    outside = tmp_path / "Ngoai" / "a.pdf"
    write_pdf(path, [note("amethyst")])
    scene.run()
    outside.parent.mkdir(parents=True)
    shutil.move(str(path), str(outside))
    scene.clock.now = T0 + DAY
    gone = scene.run()
    assert gone.deleted == 1
    assert scene.found("amethyst") == set()
    scene.clock.now = T0 + 2 * DAY
    shutil.move(str(outside), str(path))
    spy = ScriptedExtractor()

    back = scene.run(spy)

    assert (back.moved, back.new) == (1, 0)
    assert spy.calls == 0
    assert page_texts(scene.db, path) == [note("amethyst")]
    assert scene.found("amethyst") == {path}


def test_moved_out_and_back_after_31_days_is_extracted_again(scene: Scene, tmp_path: Path) -> None:
    path = scene.root / "a.pdf"
    outside = tmp_path / "Ngoai" / "a.pdf"
    write_pdf(path, [note("garnet")])
    scene.run()
    outside.parent.mkdir(parents=True)
    shutil.move(str(path), str(outside))
    scene.clock.now = T0 + DAY
    scene.run()
    scene.clock.now = T0 + DAY + 31 * DAY
    shutil.move(str(outside), str(path))
    spy = ScriptedExtractor()

    back = scene.run(spy)

    assert (back.moved, back.new) == (0, 1)
    assert spy.calls == 1
    assert scene.found("garnet") == {path}


# --- root offline -------------------------------------------------------------------------


def test_offline_root_keeps_files_searchable_and_recovers_without_extraction(
    scene: Scene,
) -> None:
    path = scene.root / "a.pdf"
    write_pdf(path, [note("obsidian")])
    scene.run()
    away = scene.root.with_name("source_away")
    scene.root.rename(away)
    spy = ScriptedExtractor()

    offline = scene.run(spy)

    assert (offline.deleted, offline.new) == (0, 0)
    assert spy.calls == 0
    record = file_row(scene.db, path)
    assert record is not None and record.state is FileState.OFFLINE
    assert page_texts(scene.db, path) == [note("obsidian")]
    assert scene.found("obsidian") == {path}

    away.rename(scene.root)
    back = scene.run(spy)

    assert (back.deleted, back.new, back.touched) == (0, 0, 1)
    assert spy.calls == 0
    restored = file_row(scene.db, path)
    assert restored is not None and restored.state is FileState.COMPLETE
    assert scene.found("obsidian") == {path}


# --- temp files, reads that change, locks -------------------------------------------------


def test_word_owner_file_is_ignored_in_index_and_search(scene: Scene) -> None:
    real = scene.root / "a.pdf"
    temp = scene.root / "~$hop dong.docx"
    write_pdf(real, [note("jade")])
    write_docx(temp)

    summary = scene.run()

    assert (summary.new, summary.failed) == (1, 0)
    assert file_row(scene.db, temp) is None
    assert failure_or_none(scene.db, temp) is None
    assert scene.found("jade") == {real}


def test_file_changed_while_reading_is_absent_from_search_until_retry(scene: Scene) -> None:
    path = scene.root / "b.pdf"
    write_pdf(path, [note("garnet"), "trang hai"])

    summary = scene.run(ScriptedExtractor(bump_mtime))

    assert summary.failed == 1
    assert_reason(scene.db, path, FailureReason.CHANGED_WHILE_READING)
    assert scene.found("garnet") == set()
    retry = scene.run()
    assert retry.new == 1
    assert scene.found("garnet") == {path}


@WINDOWS_ONLY
@pytest.mark.windows
def test_locked_new_file_is_recorded_then_indexed_after_unlock(scene: Scene) -> None:
    path = scene.root / "c.pdf"
    write_pdf(path, [note("beryl")])

    with held_exclusively(path):
        summary = scene.run()

    assert (summary.failed, summary.new) == (1, 0)
    assert_reason(scene.db, path, FailureReason.LOCKED)
    assert file_row(scene.db, path) is None
    assert scene.found("beryl") == set()
    retry = scene.run()
    assert retry.new == 1
    assert scene.found("beryl") == {path}


@WINDOWS_ONLY
@pytest.mark.windows
def test_locked_changed_file_keeps_previous_version_in_search(scene: Scene) -> None:
    path = scene.root / "c.pdf"
    write_pdf(path, [note("agate")])
    scene.run()
    write_pdf(path, [note("opal"), "trang moi dai hon"])

    with held_exclusively(path):
        summary = scene.run()

    assert summary.failed == 1
    assert_reason(scene.db, path, FailureReason.LOCKED)
    assert scene.found("agate") == {path}
    assert scene.found("opal") == set()
    unlocked = scene.run()
    assert unlocked.changed == 1
    assert scene.found("opal") == {path}
    assert scene.found("agate") == set()


@WINDOWS_ONLY
@pytest.mark.windows
def test_byte_locked_file_is_recorded_as_failure_and_retried(scene: Scene) -> None:
    path = scene.root / "d.pdf"
    write_pdf(path, [note("cobalt")])

    with byte_locked(path):
        summary = scene.run()

    # A read through a byte-range lock fails with EACCES, which the walker maps to
    # PERMISSION_DENIED; either code means "not indexed, retry on the next run".
    assert summary.failed == 1
    failure = failure_or_none(scene.db, path)
    assert failure is not None
    assert failure.reason in (FailureReason.LOCKED, FailureReason.PERMISSION_DENIED)
    assert scene.found("cobalt") == set()
    retry = scene.run()
    assert retry.new == 1
    assert scene.found("cobalt") == {path}


@pytest.mark.parametrize("refusal", ["refused open", "read refused by a byte-range lock"])
def test_refused_open_is_recorded_as_locked_and_the_run_goes_on(scene: Scene, refusal: str) -> None:
    """Regression (M2-T12, M3-T12): a refused open raised FileLockedError, which escaped the
    detector and aborted the whole run; a read refused by a byte-range lock was recorded as
    permission_denied. Both are one file's failure with reason `locked`; the others still index."""
    locked = scene.root / "a.pdf"
    free = scene.root / "b.pdf"
    write_pdf(locked, [note("onyx")])
    write_pdf(free, [note("topaz")])

    def refuse_locked(path: Path) -> str:
        if path == locked:
            if refusal == "refused open":
                raise FileLockedError("file is locked or access is denied", path=path)
            raise PermissionError(13, "Permission denied")
        return hash_file(path)

    service = IndexingService(
        Settings(roots=(scene.root,)),
        connect=lambda: open_migrated_index(scene.db),
        registry=ExtractorRegistry([PdfExtractor()]),
        hasher=refuse_locked,
        clock=scene.clock,
    )

    summary = service.run(RunKind.MANUAL)

    assert (summary.new, summary.failed) == (1, 1)
    assert_reason(scene.db, locked, FailureReason.LOCKED)
    assert file_row(scene.db, locked) is None
    assert scene.found("topaz") == {free}
    assert scene.found("onyx") == set()
