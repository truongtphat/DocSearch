"""The folder pane's lazy listing (M14-T09): folders only, sorted, hidden and excluded skipped."""

from __future__ import annotations

from pathlib import Path

from docsearch.services.folder_tree import FolderTree


def _make(root: Path, *names: str) -> None:
    for name in names:
        (root / name).mkdir(parents=True)


def test_lists_only_subfolders_one_level_down(tmp_path: Path) -> None:
    _make(tmp_path, "2024", "2023", "2024/deep")
    (tmp_path / "note.pdf").write_bytes(b"%PDF-")
    assert FolderTree().children(tmp_path) == (tmp_path / "2023", tmp_path / "2024")


def test_sorted_case_insensitively(tmp_path: Path) -> None:
    _make(tmp_path, "beta", "Alpha", "gamma")
    names = [child.name for child in FolderTree().children(tmp_path)]
    assert names == ["Alpha", "beta", "gamma"]


def test_hidden_and_excluded_names_are_skipped(tmp_path: Path) -> None:
    _make(tmp_path, ".git", "$RECYCLE.BIN", "Contracts")
    tree = FolderTree(excluded=("$recycle.bin",))
    assert tree.children(tmp_path) == (tmp_path / "Contracts",)


def test_a_folder_with_no_subfolders_is_empty(tmp_path: Path) -> None:
    _make(tmp_path, "leaf")
    assert FolderTree().children(tmp_path / "leaf") == ()


def test_missing_folder_gives_no_children(tmp_path: Path) -> None:
    assert FolderTree().children(tmp_path / "absent") == ()


def test_children_are_paths_under_the_given_folder(tmp_path: Path) -> None:
    _make(tmp_path, "one")
    (child,) = FolderTree().children(tmp_path)
    assert child == tmp_path / "one"
    assert child.is_dir()
