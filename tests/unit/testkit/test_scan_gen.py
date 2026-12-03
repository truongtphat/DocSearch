# PyMuPDF (pymupdf) ships without type hints, so mypy strict reports its calls.
# mypy: disable-error-code="no-untyped-call"
"""Tests for fake scans: image-only PDFs with the same pages, size and truth as set A."""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from docsearch_testkit.__main__ import main
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import Profile, generate_scans, load_profiles, make_scanned_copy
from docsearch_testkit.truth import read_truth

PROFILE_NAMES = ("clean_300", "office_scan", "poor_fax", "phone_photo")
EXPECTED_DPI = {"clean_300": 300, "office_scan": 300, "poor_fax": 200, "phone_photo": 200}


@pytest.fixture(scope="module")
def set_a(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Three set A documents shared by the module's tests."""
    folder = tmp_path_factory.mktemp("set_a")
    generate_set_a(folder, count=3, seed=1234)
    return folder


@pytest.fixture(scope="module")
def scans(tmp_path_factory: pytest.TempPathFactory, set_a: Path) -> Path:
    """All four profiles generated from the shared set A."""
    folder = tmp_path_factory.mktemp("scans")
    generate_scans(set_a, folder, list(PROFILE_NAMES))
    return folder


def _set_a_pdfs(set_a: Path) -> list[Path]:
    return sorted(set_a.rglob("*.pdf"))


def test_load_profiles_and_unknown_effect(tmp_path: Path) -> None:
    profiles = load_profiles()
    assert set(profiles) == set(PROFILE_NAMES)
    for name, dpi in EXPECTED_DPI.items():
        assert profiles[name].dpi == dpi
        assert profiles[name].name == name
    bad = tmp_path / "bad.toml"
    bad.write_text('[broken]\ndpi = 200\nsteps = [{name="nope"}]\n', encoding="utf-8")
    with pytest.raises(ValueError, match="broken") as info:
        load_profiles(bad)
    assert "nope" in str(info.value)


def test_load_profiles_rejects_bad_dpi(tmp_path: Path) -> None:
    bad = tmp_path / "dpi.toml"
    bad.write_text("[zero]\ndpi = 0\nsteps = []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="zero"):
        load_profiles(bad)


def test_generate_scans_writes_one_folder_per_profile(set_a: Path, scans: Path) -> None:
    for name in PROFILE_NAMES:
        for src in _set_a_pdfs(set_a):
            rel = src.relative_to(set_a)
            assert (scans / name / rel).is_file()


def test_generate_scans_rejects_unknown_profile(set_a: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="no_such"):
        generate_scans(set_a, tmp_path, ["no_such"])


def test_scanned_pdf_has_no_text(scans: Path) -> None:
    for name in PROFILE_NAMES:
        for pdf in sorted((scans / name).rglob("*.pdf")):
            with pymupdf.open(str(pdf)) as doc:
                for page in doc:
                    assert page.get_text().strip() == ""
                    assert len(page.get_images()) == 1


def test_scanned_truth_matches_source(set_a: Path, scans: Path) -> None:
    for name in PROFILE_NAMES:
        for src in _set_a_pdfs(set_a):
            dst = scans / name / src.relative_to(set_a)
            source_truth = read_truth(src)
            scanned_truth = read_truth(dst)
            assert scanned_truth.units == source_truth.units
            assert scanned_truth.file == source_truth.file
            assert scanned_truth.profile == name


def test_page_count_and_size_preserved(set_a: Path, scans: Path) -> None:
    for src in _set_a_pdfs(set_a):
        dst = scans / "office_scan" / src.relative_to(set_a)
        with pymupdf.open(str(src)) as original, pymupdf.open(str(dst)) as scanned:
            assert scanned.page_count == original.page_count
            for before, after in zip(original, scanned, strict=True):
                assert after.rect.width == pytest.approx(before.rect.width)
                assert after.rect.height == pytest.approx(before.rect.height)


def test_embedded_image_matches_profile_dpi(set_a: Path, scans: Path) -> None:
    src = _set_a_pdfs(set_a)[0]
    for name in PROFILE_NAMES:
        with pymupdf.open(str(scans / name / src.relative_to(set_a))) as doc:
            page = doc[0]
            image_width = page.get_image_info()[0]["width"]
            expected = page.rect.width * EXPECTED_DPI[name] / 72
            assert image_width == pytest.approx(expected, abs=1)


def test_same_seed_gives_same_pixels(set_a: Path, tmp_path: Path) -> None:
    src = _set_a_pdfs(set_a)[0]
    profile = load_profiles()["poor_fax"]
    first = tmp_path / "first.pdf"
    second = tmp_path / "second.pdf"
    make_scanned_copy(src, first, profile, seed=5)
    make_scanned_copy(src, second, profile, seed=5)
    assert _render_bytes(first) == _render_bytes(second)


def test_profile_name_is_recorded_in_truth(set_a: Path, tmp_path: Path) -> None:
    src = _set_a_pdfs(set_a)[0]
    dst = tmp_path / "copy.pdf"
    make_scanned_copy(src, dst, Profile(name="custom", dpi=72, steps=()), seed=1)
    assert read_truth(dst).profile == "custom"


def test_cli_scans_prints_count(
    set_a: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["scans", "--set-a", str(set_a), "--out", str(tmp_path), "--profiles", "clean_300"])
    assert code == 0
    assert capsys.readouterr().out.strip() == "generated 3 scanned files"
    assert len(list((tmp_path / "clean_300").rglob("*.pdf"))) == 3


def _render_bytes(pdf: Path) -> bytes:
    with pymupdf.open(str(pdf)) as doc:
        return doc[0].get_pixmap(dpi=72).samples
