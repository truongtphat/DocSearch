"""PreviewCache: validity by size and mtime, atomic writes, LRU cap, hashed names (M8-T13)."""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from pathlib import Path

import pytest

from docsearch.services.preview_cache import PreviewCache

SECRET_NAME = "zz-private-report.docx"
ONE_HOUR = 3600
ONE_SECOND_NS = 10**9


class Clock:
    """A fake clock: the test moves ``now`` to decide which use is the most recent."""

    def __init__(self, now: float = 1_000.0) -> None:
        self.now = now

    def __call__(self) -> float:
        return self.now


def _render(payload: bytes = b"") -> Callable[[Path], None]:
    def render(target: Path) -> None:
        target.write_bytes(b"%PDF-fake " + payload)

    return render


def _source(tmp_path: Path, name: str = SECRET_NAME, data: bytes = b"synthetic body") -> Path:
    folder = tmp_path / "originals"
    folder.mkdir(exist_ok=True)
    path = folder / name
    path.write_bytes(data)
    return path


def _cache_files(root: Path) -> list[Path]:
    return sorted(path for path in root.rglob("*") if path.is_file())


def _bump_mtime(path: Path) -> None:
    info = path.stat()
    os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns + ONE_SECOND_NS))


def test_miss_then_hit_returns_the_rendered_pdf(tmp_path: Path) -> None:
    cache = PreviewCache(tmp_path / "cache", clock=Clock())
    source = _source(tmp_path)

    assert cache.get(source) is None
    pdf = cache.put(source, _render(b"one"))

    assert cache.get(source) == pdf
    assert pdf.read_bytes() == b"%PDF-fake one"


def test_sidecar_stores_size_and_mtime_of_the_original(tmp_path: Path) -> None:
    cache = PreviewCache(tmp_path / "cache", clock=Clock())
    source = _source(tmp_path)

    pdf = cache.put(source, _render())

    info = source.stat()
    stored = json.loads(pdf.with_suffix(".json").read_text(encoding="utf-8"))
    assert stored == {"size": info.st_size, "mtime_ns": info.st_mtime_ns}


def test_changed_mtime_is_a_miss_and_removes_the_old_files(tmp_path: Path) -> None:
    root = tmp_path / "cache"
    cache = PreviewCache(root, clock=Clock())
    source = _source(tmp_path)
    cache.put(source, _render())

    _bump_mtime(source)

    assert cache.get(source) is None
    assert _cache_files(root) == []


def test_changed_size_is_a_miss_and_removes_the_old_files(tmp_path: Path) -> None:
    root = tmp_path / "cache"
    cache = PreviewCache(root, clock=Clock())
    source = _source(tmp_path)
    cache.put(source, _render())

    source.write_bytes(b"a longer synthetic body than before")

    assert cache.get(source) is None
    assert _cache_files(root) == []


def test_unreadable_sidecar_is_a_miss(tmp_path: Path) -> None:
    root = tmp_path / "cache"
    cache = PreviewCache(root, clock=Clock())
    source = _source(tmp_path)
    pdf = cache.put(source, _render())
    pdf.with_suffix(".json").write_text("not json", encoding="utf-8")

    assert cache.get(source) is None
    assert _cache_files(root) == []


def test_forget_removes_both_files_and_missing_files_are_fine(tmp_path: Path) -> None:
    root = tmp_path / "cache"
    cache = PreviewCache(root, clock=Clock())
    source = _source(tmp_path)
    cache.put(source, _render())

    cache.forget(source)
    cache.forget(source)

    assert cache.get(source) is None
    assert _cache_files(root) == []


def test_eviction_removes_the_least_recently_used_pair(tmp_path: Path) -> None:
    clock = Clock(now=1_000.0)
    root = tmp_path / "cache"
    cache = PreviewCache(root, max_bytes=250, clock=clock)
    first, second, third = (_source(tmp_path, f"doc-{n}.docx") for n in range(3))
    payload = b"x" * 100

    clock.now = 1.0
    cache.put(first, _render(payload))
    clock.now = 2.0
    cache.put(second, _render(payload))
    clock.now = 3.0
    assert cache.get(first) is not None  # a use makes the first file the most recent
    clock.now = 4.0
    cache.put(third, _render(payload))

    assert cache.get(second) is None
    assert cache.get(first) is not None
    assert cache.get(third) is not None


def test_render_that_raises_leaves_no_files(tmp_path: Path) -> None:
    root = tmp_path / "cache"
    cache = PreviewCache(root, clock=Clock())
    source = _source(tmp_path)

    def failing_render(target: Path) -> None:
        target.write_bytes(b"partial")
        raise RuntimeError("renderer stopped")

    with pytest.raises(RuntimeError):
        cache.put(source, failing_render)

    assert _cache_files(root) == []
    assert cache.get(source) is None


def test_cache_paths_never_contain_the_file_name(tmp_path: Path) -> None:
    root = tmp_path / "cache"
    cache = PreviewCache(root, clock=Clock())
    source = _source(tmp_path)
    cache.put(source, _render())

    files = _cache_files(root)

    assert len(files) == 2
    for path in files:
        assert "zz-private" not in path.name
        assert "zz-private" not in path.read_text(encoding="latin-1")
        assert len(path.parent.name) == 2


def test_put_never_changes_the_original(tmp_path: Path) -> None:
    cache = PreviewCache(tmp_path / "cache", clock=Clock())
    source = _source(tmp_path, data=b"original bytes")
    before = (source.read_bytes(), source.stat().st_mtime_ns)

    def read_only_render(target: Path) -> None:
        target.write_bytes(source.read_bytes()[:4])

    cache.put(source, read_only_render)

    assert (source.read_bytes(), source.stat().st_mtime_ns) == before


def test_stray_temporary_files_older_than_an_hour_are_removed(tmp_path: Path) -> None:
    clock = Clock(now=10_000.0)
    root = tmp_path / "cache"
    folder = root / "ab"
    folder.mkdir(parents=True)
    old = folder / "old.pdf.tmp-123"
    fresh = folder / "fresh.pdf.tmp-456"
    old.write_bytes(b"stale")
    fresh.write_bytes(b"busy")
    os.utime(old, (clock.now - ONE_HOUR - 1, clock.now - ONE_HOUR - 1))
    os.utime(fresh, (clock.now - 60, clock.now - 60))
    cache = PreviewCache(root, max_bytes=10**9, clock=clock)

    cache.evict()

    assert not old.exists()
    assert fresh.exists()
