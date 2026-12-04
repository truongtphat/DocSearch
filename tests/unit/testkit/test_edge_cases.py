# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Unit tests of the set C generator: every case exists, has the promised shape and outcome."""

from __future__ import annotations

import sys
import unicodedata
from collections.abc import Sequence
from pathlib import Path

import pymupdf
import pytest

from docsearch.common.fs import to_os_path
from docsearch.domain.enums import FailureReason
from docsearch_testkit.__main__ import main
from docsearch_testkit.edge_cases import EdgeCase, generate_set_c

SMALL_PAGES = 3
LONG_PATH_MIN = 260


@pytest.fixture(scope="module")
def generated(tmp_path_factory: pytest.TempPathFactory) -> list[EdgeCase]:
    """Set C with a small tiny-pages case, generated once for this module."""
    root = tmp_path_factory.mktemp("set_c") / "set_c"
    return generate_set_c(root, big_pages=SMALL_PAGES)


def _in_folder(cases: Sequence[EdgeCase], folder: str) -> list[EdgeCase]:
    return [case for case in cases if folder in case.path.parts]


def _only(cases: Sequence[EdgeCase], folder: str) -> Path:
    matches = _in_folder(cases, folder)
    assert len(matches) == 1, f"expected one case in folder {folder!r}, found {len(matches)}"
    return matches[0].path


def _os_file(path: Path) -> Path:
    """The path as the OS API takes it (long paths need the extended prefix on Windows)."""
    return Path(to_os_path(path))


def test_every_case_is_a_file_with_an_outcome(generated: list[EdgeCase]) -> None:
    assert len(generated) >= 13
    for case in generated:
        assert _os_file(case.path).is_file(), case.path
        assert case.expected in ("indexed", "failed")


def test_reasons_cover_the_edge_case_list(generated: list[EdgeCase]) -> None:
    reasons = {case.reason for case in generated if case.reason is not None}
    expected = {
        FailureReason.ENCRYPTED,
        FailureReason.CORRUPT,
        FailureReason.EMPTY_FILE,
        FailureReason.FAKE_EXTENSION,
    }
    if sys.platform == "win32":
        expected.add(FailureReason.LOCKED)
    assert reasons == expected


def test_failed_case_needs_a_reason_and_indexed_case_has_none() -> None:
    with pytest.raises(ValueError):
        EdgeCase(Path("a.pdf"), "failed")
    with pytest.raises(ValueError):
        EdgeCase(Path("a.pdf"), "indexed", FailureReason.CORRUPT)


def test_big_pages_must_be_positive(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        generate_set_c(tmp_path / "set_c", big_pages=0)


def test_encrypted_case_needs_a_password(generated: list[EdgeCase]) -> None:
    doc = pymupdf.open(str(_only(generated, "encrypted")))
    try:
        assert doc.needs_pass
    finally:
        doc.close()


def test_corrupt_case_is_a_truncated_pdf(generated: list[EdgeCase]) -> None:
    corrupt = _only(generated, "corrupt")
    assert corrupt.read_bytes().startswith(b"%PDF-")
    complete = _only(generated, "rotated").read_bytes()
    assert corrupt.stat().st_size < len(complete)


def test_zero_byte_case_is_empty(generated: list[EdgeCase]) -> None:
    assert _only(generated, "zero_byte").stat().st_size == 0


def test_fake_cases_are_named_pdf_but_are_not_pdfs(generated: list[EdgeCase]) -> None:
    fakes = [case for case in generated if case.reason is FailureReason.FAKE_EXTENSION]
    assert len(fakes) == 2
    for fake in fakes:
        assert fake.path.suffix == ".pdf"
        assert not fake.path.read_bytes().startswith(b"%PDF-")


def test_tiny_pages_case_has_the_requested_pages(generated: list[EdgeCase]) -> None:
    path = _only(generated, "big_pages")
    doc = pymupdf.open(str(path))
    try:
        assert doc.page_count == SMALL_PAGES
    finally:
        doc.close()
    assert [case.pages for case in _in_folder(generated, "big_pages")] == [SMALL_PAGES]


def test_rotated_case_has_pages_at_90_180_and_270(generated: list[EdgeCase]) -> None:
    doc = pymupdf.open(str(_only(generated, "rotated")))
    try:
        rotations = sorted(doc[index].rotation for index in range(doc.page_count))
    finally:
        doc.close()
    assert rotations == [90, 180, 270]


def test_mixed_case_has_a_text_page_and_a_picture_page(generated: list[EdgeCase]) -> None:
    doc = pymupdf.open(str(_only(generated, "mixed")))
    try:
        text_page, picture_page = doc[0], doc[1]
        assert text_page.get_text().strip() != ""
        assert picture_page.get_text().strip() == ""
        assert len(picture_page.get_images()) == 1
    finally:
        doc.close()


def test_blank_scan_has_a_picture_and_no_text(generated: list[EdgeCase]) -> None:
    doc = pymupdf.open(str(_only(generated, "blank_scan")))
    try:
        assert doc.page_count == 1
        assert doc[0].get_text().strip() == ""
        assert len(doc[0].get_images()) == 1
    finally:
        doc.close()


def test_vietnamese_names_are_the_same_name_in_nfc_and_nfd(generated: list[EdgeCase]) -> None:
    nfc = _only(generated, "nfc")
    nfd = _only(generated, "nfd")
    assert unicodedata.is_normalized("NFC", nfc.name)
    assert unicodedata.is_normalized("NFD", nfd.name)
    assert nfc.name != nfd.name
    assert unicodedata.normalize("NFC", nfc.name) == unicodedata.normalize("NFC", nfd.name)
    assert unicodedata.normalize("NFC", nfc.parent.name) == unicodedata.normalize(
        "NFC", nfd.parent.name
    )


def test_long_path_case_is_longer_than_260_characters(generated: list[EdgeCase]) -> None:
    path = _only(generated, "long_path")
    assert len(str(path)) > LONG_PATH_MIN
    assert _os_file(path).is_file()


def test_duplicate_copies_are_byte_identical(generated: list[EdgeCase]) -> None:
    copies = [case.path for case in _in_folder(generated, "duplicates")]
    assert len(copies) == 2
    assert copies[0] != copies[1]
    assert copies[0].read_bytes() == copies[1].read_bytes()


def test_same_seed_gives_the_same_files(tmp_path: Path) -> None:
    first = generate_set_c(tmp_path / "one", big_pages=SMALL_PAGES)
    second = generate_set_c(tmp_path / "two", big_pages=SMALL_PAGES)
    assert len(first) == len(second)
    for one, two in zip(first, second, strict=True):
        assert one.path.relative_to(tmp_path / "one") == two.path.relative_to(tmp_path / "two")
        assert one.expected == two.expected
        assert one.reason == two.reason
        assert _content_of(one.path) == _content_of(two.path), one.path.name


def _content_of(path: Path) -> object:
    """What must repeat between runs. PyMuPDF writes a random trailer ID and AES draws a salt,
    so PDF bytes differ between runs: compare the page texts and rotations of readable PDFs,
    the bytes of the rest, and nothing of the encrypted file (its key is random)."""
    if path.suffix != ".pdf" or path.read_bytes()[:5] != b"%PDF-":
        return path.read_bytes()
    try:
        doc = pymupdf.open(str(path))
    except RuntimeError:
        return "unreadable"  # the truncated case; its bytes are a prefix of a random-ID file
    try:
        if doc.needs_pass:
            return "encrypted"
        return [(page.get_text(), page.rotation) for page in doc]
    finally:
        doc.close()


def test_command_line_writes_set_c(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["c", "--out", str(tmp_path / "set_c"), "--big-pages", str(SMALL_PAGES)])
    assert code == 0
    assert "edge-case files" in capsys.readouterr().out
    assert (tmp_path / "set_c" / "encrypted").is_dir()
