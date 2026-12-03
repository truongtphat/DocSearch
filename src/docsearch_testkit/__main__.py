"""Command line for the test-data generators.

Usage::

    python -m docsearch_testkit a --out DIR [--count 60] [--seed 1234]
"""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.truth import read_truth


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser; subcommands for other sets are added by later tasks."""
    parser = argparse.ArgumentParser(prog="docsearch_testkit", description=__doc__)
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    set_a = commands.add_parser("a", help="generate set A: text PDFs with ground truth")
    set_a.add_argument("--out", type=Path, required=True, help="output folder")
    set_a.add_argument("--count", type=int, default=60, help="number of documents")
    set_a.add_argument("--seed", type=int, default=1234, help="random seed")
    return parser


def _run_set_a(args: argparse.Namespace) -> int:
    paths = generate_set_a(args.out, count=args.count, seed=args.seed)
    pages = sum(len(read_truth(path).units) for path in paths)
    print(f"generated {len(paths)} files, {pages} pages")
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "a":
        return _run_set_a(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
