"""Folder containment on path parts (M14-T24): no prefix tricks, no disk access."""

from __future__ import annotations

from pathlib import Path

from docsearch.common.folder_match import FolderSet, path_key

ROOT = Path("D:/Docs")


def test_similar_names_are_not_inside_each_other() -> None:
    folders = FolderSet([ROOT / "A"])
    assert not folders.contains(ROOT / "AB" / "x.pdf")
    assert not folders.contains(ROOT / "A_1" / "x.pdf")
    assert not folders.contains(ROOT / "A%" / "x.pdf")
    assert folders.contains(ROOT / "A" / "x.pdf")
    assert folders.contains(ROOT / "A")


def test_wildcard_characters_are_plain_text() -> None:
    folders = FolderSet([ROOT / "A_%"])
    assert folders.contains(ROOT / "A_%" / "x.pdf")
    assert not folders.contains(ROOT / "AB" / "x.pdf")
    assert not folders.contains(ROOT / "A-1" / "x.pdf")


def test_most_specific_folder_wins() -> None:
    folders = FolderSet([ROOT / "A", ROOT / "A" / "keep"])
    assert folders.containing(ROOT / "A" / "keep" / "k.pdf") == ROOT / "A" / "keep"
    assert folders.containing(ROOT / "A" / "other.pdf") == ROOT / "A"
    assert folders.containing(ROOT / "B" / "b.pdf") is None


def test_exact_folder_match_only_for_listed_folders() -> None:
    folders = FolderSet([ROOT / "A" / "keep"])
    assert folders.has_same(ROOT / "A" / "keep")
    assert not folders.has_same(ROOT / "A")
    assert not folders.has_same(ROOT / "A" / "keep" / "deeper")


def test_vietnamese_case_difference_is_the_same_folder() -> None:
    folders = FolderSet([ROOT / "Hồ Sơ"])
    assert folders.contains(ROOT / "HỒ SƠ" / "tờ khai.pdf")
    assert folders.contains(ROOT / "hồ sơ" / "a.docx")
    assert not folders.contains(ROOT / "Hồ Sơ Mới" / "a.docx")


def test_key_of_a_path_is_its_parts() -> None:
    assert path_key(ROOT / "A") == path_key(Path(str(ROOT / "A")))
    assert len(path_key(ROOT / "A")) == len(ROOT.parts) + 1


def test_empty_set_contains_nothing() -> None:
    folders = FolderSet([])
    assert len(folders) == 0
    assert folders.containing(ROOT / "A") is None
