"""Command line of the OCR benchmark: options, the run, the report files and the exit codes.

Exit codes: 0 ok; 1 an OCR call failed during the run; 2 usage or missing data (Tesseract,
language files, the real-data folder or its layout). argparse itself exits 2 on bad options.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

from docsearch.common.errors import DocSearchError
from docsearch.ocr.base import OcrUnavailableError
from docsearch_testkit.ocr_bench.corpus import (
    BenchDataError,
    build_set_a,
    real_data_folder,
    set_b_cases,
)
from docsearch_testkit.ocr_bench.engines import (
    RealOcr,
    TessdataFolders,
    default_tessdata,
    preflight,
)
from docsearch_testkit.ocr_bench.grid import (
    DPIS,
    PROFILES,
    QUICK_DPIS,
    PageCase,
    build_grid,
    recommend,
    summarize,
)
from docsearch_testkit.ocr_bench.report import json_report, markdown_report
from docsearch_testkit.ocr_bench.runner import OcrFn, run_grid

EXIT_OK = 0
EXIT_FAILED = 1
EXIT_USAGE = 2
DEFAULT_COUNT = 12
QUICK_COUNT = 1
DEFAULT_OUT = Path("reports") / "m3"
REAL_OUT = Path("reports") / "real"
SET_A_TITLE = "Set A (synthetic, no coverage block)"
SET_B_TITLE = "Set B (owner's samples, aggregates only)"
SET_A_STEM = "ocr_benchmark_set_a"
SET_B_STEM = "ocr_benchmark_set_b"
WORK_DIR = "work"

OcrFactory = Callable[[TessdataFolders, Path], OcrFn]


def build_parser() -> argparse.ArgumentParser:
    """The option parser; its help text documents the set B folder layout."""
    parser = argparse.ArgumentParser(
        prog="ocr_benchmark.py",
        description=(
            "Measure CER, accent-insensitive CER, seconds per page and peak memory of the OCR "
            "grid (DPI x model x engine/preprocessing) on set A, or on the owner's set B with "
            "--real. Prints a Markdown table per profile and recommends the lowest-CER setting."
        ),
        epilog=(
            "set B layout: $DOCSEARCH_REAL_DATA/ocr_truth/ holds, for each document, <name>.pdf "
            "and <name>.txt (UTF-8 corrected text, one block per page, blocks separated by a "
            "form feed). The block count must equal the PDF's page count. Output is aggregates "
            "only; with --real the default --out is reports/real/ (git-ignored)."
        ),
    )
    parser.add_argument("--out", type=Path, default=None, help="output folder for .md and .json")
    parser.add_argument(
        "--count", type=int, default=DEFAULT_COUNT, help="set A documents (default 12)"
    )
    parser.add_argument(
        "--quick", action="store_true", help="DPI 300 only and at most 1 set A document"
    )
    parser.add_argument("--real", action="store_true", help="run set B instead of set A")
    parser.add_argument(
        "--tessdata-fast",
        type=Path,
        default=None,
        help="tessdata_fast folder (default: LOCALAPPDATA)",
    )
    parser.add_argument(
        "--tessdata-best",
        type=Path,
        default=None,
        help="tessdata_best folder (default: LOCALAPPDATA)",
    )
    return parser


def main(
    argv: Sequence[str] | None = None,
    ocr_factory: OcrFactory | None = None,
    env: Mapping[str, str] | None = None,
) -> int:
    """Run the benchmark and return the exit code. ``ocr_factory`` lets tests use a fake OCR."""
    args = build_parser().parse_args(argv)
    try:
        return _run(args, ocr_factory, os.environ if env is None else env)
    except (BenchDataError, OcrUnavailableError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_USAGE
    except DocSearchError as exc:
        print(f"error: OCR benchmark stopped: {exc}", file=sys.stderr)
        return EXIT_FAILED


def _run(args: argparse.Namespace, ocr_factory: OcrFactory | None, env: Mapping[str, str]) -> int:
    if args.count < 1:
        raise BenchDataError("--count must be at least 1")
    tessdata = _tessdata_from(args)
    if ocr_factory is None:
        preflight(tessdata)
        ocr_factory = _real_factory
    dpis = QUICK_DPIS if args.quick else DPIS
    cases, title, stem, out = _cases_for(args, env)
    configs = build_grid(dpis)
    print(f"{len(cases)} pages, {len(configs)} configurations", file=sys.stderr)
    measurements = run_grid(
        cases, configs, ocr_factory(tessdata, out / WORK_DIR), progress=_progress
    )
    summaries = summarize(measurements)
    best = recommend(summaries)
    out.mkdir(parents=True, exist_ok=True)
    markdown = markdown_report(title, summaries, best)
    (out / f"{stem}.md").write_text(markdown, encoding="utf-8")
    payload = json_report(title, summaries, best)
    (out / f"{stem}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(markdown)
    print(f"wrote {out / (stem + '.md')} and {out / (stem + '.json')}", file=sys.stderr)
    return EXIT_OK


def _cases_for(
    args: argparse.Namespace, env: Mapping[str, str]
) -> tuple[list[PageCase], str, str, Path]:
    """The page cases, report title, file stem and output folder of the chosen set."""
    if args.real:
        cases = set_b_cases(real_data_folder(env))
        return cases, SET_B_TITLE, SET_B_STEM, args.out or REAL_OUT
    count = min(args.count, QUICK_COUNT) if args.quick else args.count
    out = args.out or DEFAULT_OUT
    cases = build_set_a(out / WORK_DIR, count, PROFILES)
    return cases, SET_A_TITLE, SET_A_STEM, out


def _tessdata_from(args: argparse.Namespace) -> TessdataFolders:
    default = default_tessdata()
    return TessdataFolders(
        fast=args.tessdata_fast or default.fast, best=args.tessdata_best or default.best
    )


def _real_factory(tessdata: TessdataFolders, scratch: Path) -> OcrFn:
    """The shipped engines. They keep their scratch files in the system temp folder."""
    return RealOcr(tessdata)


def _progress(message: str) -> None:
    print(message, file=sys.stderr)
