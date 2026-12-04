"""The last-results cache behind ``docsearch open N``: round trip, format checks, no snippets."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from docsearch.common.paths import ENV_DATA_DIR
from docsearch.search.results_cache import (
    CACHE_FILE_NAME,
    CachedHit,
    ResultsCacheError,
    find_hit,
    load_results,
    results_cache_path,
    save_results,
)

HITS = (
    CachedHit(number=1, path=Path("D:\\Tài liệu\2024\\Hợp đồng thuê nhà.pdf"), page=2),
    CachedHit(number=2, path=Path(r"D:\Tai lieu\Mau hop dong.docx"), page=1),
)


def test_round_trip_keeps_paths_and_pages(tmp_path: Path) -> None:
    target = tmp_path / CACHE_FILE_NAME

    save_results(target, HITS)

    assert load_results(target) == HITS


def test_save_replaces_the_previous_list(tmp_path: Path) -> None:
    target = tmp_path / CACHE_FILE_NAME
    save_results(target, HITS)

    save_results(target, HITS[:1])

    assert load_results(target) == HITS[:1]
    assert sorted(p.name for p in tmp_path.iterdir()) == [CACHE_FILE_NAME]


def test_saved_file_holds_only_number_path_and_page(tmp_path: Path) -> None:
    target = tmp_path / CACHE_FILE_NAME

    save_results(target, HITS)

    payload = json.loads(target.read_text(encoding="utf-8"))
    assert set(payload) == {"version", "hits"}
    assert all(set(entry) == {"number", "path", "page"} for entry in payload["hits"])


def test_missing_cache_asks_for_a_search(tmp_path: Path) -> None:
    with pytest.raises(ResultsCacheError, match="run docsearch search first"):
        load_results(tmp_path / CACHE_FILE_NAME)


@pytest.mark.parametrize(
    "content",
    [
        "not json at all",
        json.dumps([1, 2, 3]),
        json.dumps({"version": 99, "hits": []}),
        json.dumps({"version": 1}),
        json.dumps({"version": 1, "hits": "nope"}),
        json.dumps({"version": 1, "hits": [{"number": "1", "path": "a.pdf", "page": 1}]}),
        json.dumps({"version": 1, "hits": [{"number": 1, "path": "a.pdf"}]}),
    ],
)
def test_bad_cache_content_is_reported(tmp_path: Path, content: str) -> None:
    target = tmp_path / CACHE_FILE_NAME
    target.write_text(content, encoding="utf-8")

    with pytest.raises(ResultsCacheError, match="unreadable"):
        load_results(target)


def test_find_hit_returns_the_numbered_entry() -> None:
    assert find_hit(HITS, 2) == HITS[1]


def test_find_hit_rejects_unknown_numbers() -> None:
    with pytest.raises(ResultsCacheError, match="no result 9"):
        find_hit(HITS, 9)


def test_save_failure_is_a_cache_error(tmp_path: Path) -> None:
    blocker = tmp_path / "not a folder"
    blocker.write_text("x", encoding="utf-8")

    with pytest.raises(ResultsCacheError, match="cannot save"):
        save_results(blocker / CACHE_FILE_NAME, HITS)


def test_cache_lives_in_the_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_DATA_DIR, str(tmp_path / "data"))

    assert results_cache_path() == tmp_path / "data" / CACHE_FILE_NAME
