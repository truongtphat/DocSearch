"""Measure the cost of encrypting the index at rest with Windows DPAPI (M6-T07).

Synthetic data only: the script generates one-page PDFs with fictional text (testkit), indexes
them with the real indexing service, and measures three options on that index:

* A - plain ``index.db`` (the default storage, the baseline).
* B - whole-file DPAPI: the index is sealed as 1 MiB DPAPI chunks when the app stops, unsealed
  to a plaintext working copy when it starts, and the copy is sealed again and deleted at stop.
* C - NTFS EFS or BitLocker is not measured here; it is described in the findings file.

Run from the repository root with the project venv (Windows only):
    .venv\\Scripts\\python scripts/bench_encryption.py --help

The script prints one JSON object of aggregate numbers to stdout. It never prints paths or
document text. Everything is written under a temporary folder that is removed at the end.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import struct
import sys
import tempfile
from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.common.timing import Stopwatch
from docsearch.config.settings import Settings
from docsearch.domain.enums import RunKind
from docsearch.index.db import connect
from docsearch.index.migrate import open_migrated_index
from docsearch.platform.dpapi import protect, unprotect
from docsearch.services.indexing import IndexingService
from docsearch.services.search import SearchService
from docsearch_testkit.bulk_tree import generate_bulk_tree, token_for

CHUNK_BYTES = 1024 * 1024
DEFAULT_FILES = 2000
QUERY_COUNT = 20
CYCLES = 3
P50 = 50
P95 = 95
LENGTH_FORMAT = ">I"
SIDECAR_SUFFIXES = ("-wal", "-shm")

Transform = Callable[[bytes], bytes]


def percentile(samples: Sequence[float], pct: int) -> float:
    """Nearest-rank percentile of ``samples`` (``pct`` in 1..100)."""
    if not samples:
        raise ValueError("no samples")
    ordered = sorted(samples)
    rank = math.ceil(pct / 100 * len(ordered))
    return ordered[rank - 1]


def sha256_of(path: Path) -> str:
    """Hex SHA-256 of a file, read in chunks."""
    digest = hashlib.sha256()
    with path.open("rb") as reader:
        while chunk := reader.read(CHUNK_BYTES):
            digest.update(chunk)
    return digest.hexdigest()


def seal(src: Path, dst: Path, transform: Transform) -> int:
    """Write ``src`` to ``dst`` as length-prefixed blobs of ``transform(chunk)``.

    Returns the number of bytes written.
    """
    written = 0
    with src.open("rb") as reader, dst.open("wb") as writer:
        while chunk := reader.read(CHUNK_BYTES):
            blob = transform(chunk)
            writer.write(struct.pack(LENGTH_FORMAT, len(blob)))
            writer.write(blob)
            written += struct.calcsize(LENGTH_FORMAT) + len(blob)
    return written


def unseal(src: Path, dst: Path, transform: Transform) -> None:
    """Undo :func:`seal`: write ``transform(blob)`` for each length-prefixed blob in ``src``."""
    header_size = struct.calcsize(LENGTH_FORMAT)
    with src.open("rb") as reader, dst.open("wb") as writer:
        while header := reader.read(header_size):
            if len(header) != header_size:
                raise RuntimeError("sealed index is truncated")
            (length,) = struct.unpack(LENGTH_FORMAT, header)
            blob = reader.read(length)
            if len(blob) != length:
                raise RuntimeError("sealed index is truncated")
            writer.write(transform(blob))


def checkpoint(db: Path) -> None:
    """Fold the WAL into ``db`` and close it, so that ``db`` alone holds the whole index."""
    conn = connect(db)
    try:
        conn.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchall()
    finally:
        conn.close()


def remove_index_files(db: Path) -> None:
    """Delete ``db`` and any WAL or shared-memory side files beside it."""
    db.unlink(missing_ok=True)
    for suffix in SIDECAR_SUFFIXES:
        db.with_name(db.name + suffix).unlink(missing_ok=True)


def query_tokens(files: int) -> list[str]:
    """Tokens of ``QUERY_COUNT`` files spread over the tree; each token matches one page."""
    return [token_for(index * files // QUERY_COUNT) for index in range(QUERY_COUNT)]


def measure_searches(db: Path, tokens: Sequence[str]) -> list[float]:
    """Seconds per search over ``tokens`` after one untimed warm-up pass.

    Raises:
        RuntimeError: a token did not match exactly one page (the index is wrong).
    """
    search = SearchService(Settings(), connect=lambda: open_migrated_index(db))
    for token in tokens:
        search.search(token)
    latencies: list[float] = []
    for token in tokens:
        with Stopwatch() as watch:
            result = search.search(token)
        if result.total != 1:
            raise RuntimeError("benchmark query did not match exactly one page")
        latencies.append(watch.elapsed)
    return latencies


def latency_summary(latencies: Sequence[float]) -> dict[str, float]:
    """p50 and p95 of search latencies, in seconds, rounded to microseconds."""
    return {
        "p50_s": round(percentile(latencies, P50), 6),
        "p95_s": round(percentile(latencies, P95), 6),
    }


def median(values: Sequence[float]) -> float:
    """Median of a non-empty sequence, rounded to microseconds."""
    return round(percentile(values, P50), 6)


def build_index(tree: Path, db: Path, files: int) -> float:
    """Index the generated tree into ``db``; return the indexing time in seconds."""
    service = IndexingService(Settings(roots=(tree,)), connect=lambda: open_migrated_index(db))
    with Stopwatch() as watch:
        summary = service.run(RunKind.MANUAL)
    if summary.new != files or summary.failed != 0:
        raise RuntimeError("indexing did not index every generated file")
    checkpoint(db)
    return round(watch.elapsed, 3)


def option_a(db: Path, tokens: Sequence[str]) -> dict[str, object]:
    """Plain file: size, search latency, and the cost of opening it at start."""
    starts: list[float] = []
    for _ in range(CYCLES):
        with Stopwatch() as watch:
            connect(db).close()
        starts.append(watch.elapsed)
    return {
        "bytes": db.stat().st_size,
        "search": latency_summary(measure_searches(db, tokens)),
        "start_s": median(starts),
        "stop_s": 0.0,
    }


def option_b(
    work: Path, db: Path, tokens: Sequence[str], digest: str, plain_bytes: int
) -> dict[str, object]:
    """Whole-file DPAPI: seal at stop, unseal at start, search on the plaintext copy.

    The plaintext copy is only ever written under ``work`` and is deleted at each stop.
    """
    sealed = work / "index.sealed"
    running = work / "running" / "index.db"
    running.parent.mkdir()
    sealed_bytes = seal(db, sealed, protect)
    remove_index_files(db)
    starts: list[float] = []
    stops: list[float] = []
    latencies: list[float] = []
    for cycle in range(CYCLES):
        with Stopwatch() as start:
            unseal(sealed, running, unprotect)
        starts.append(start.elapsed)
        if sha256_of(running) != digest:
            raise RuntimeError("restored index differs from the original")
        if cycle == 0:
            latencies = measure_searches(running, tokens)
        with Stopwatch() as stop:
            checkpoint(running)
            staging = sealed.with_name(sealed.name + ".tmp")
            sealed_bytes = seal(running, staging, protect)
            staging.replace(sealed)
            remove_index_files(running)
        stops.append(stop.elapsed)
    return {
        "sealed_bytes": sealed_bytes,
        "size_ratio": round(sealed_bytes / plain_bytes, 4),
        "search": latency_summary(latencies),
        "start_s": median(starts),
        "stop_s": median(stops),
    }


def run_benchmark(files: int) -> dict[str, object]:
    """Generate, index and measure options A and B; return the aggregate numbers."""
    with tempfile.TemporaryDirectory(prefix="docsearch-bench-") as tmp:
        work = Path(tmp)
        tree = work / "tree"
        generate_bulk_tree(tree, count=files)
        db = work / "index.db"
        index_seconds = build_index(tree, db, files)
        plain_bytes = db.stat().st_size
        digest = sha256_of(db)
        tokens = query_tokens(files)
        option_a_numbers = option_a(db, tokens)
        option_b_numbers = option_b(work, db, tokens, digest, plain_bytes)
    return {
        "files": files,
        "pages_per_file": 1,
        "index_seconds_a": index_seconds,
        "option_a": option_a_numbers,
        "option_b": option_b_numbers,
        "queries": QUERY_COUNT,
        "cycles": CYCLES,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Command line entry point; prints the JSON result and returns 0 on success."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--files", type=int, default=DEFAULT_FILES, help="synthetic files (one page each)"
    )
    args = parser.parse_args(argv)
    if args.files < QUERY_COUNT:
        parser.error(f"--files must be at least {QUERY_COUNT}")
    result = run_benchmark(args.files)
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
