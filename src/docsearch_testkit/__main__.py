"""Command line for the test-data generators.

Usage::

    python -m docsearch_testkit a --out DIR [--count 60] [--seed 1234]
    python -m docsearch_testkit scans --set-a DIR --out DIR [--profiles ...] [--seed 99]
    python -m docsearch_testkit golden --set-a DIR --out FILE.toml [--seed 7]
    python -m docsearch_testkit demo --work DIR --out DIR [--count 60]
    python -m docsearch_testkit c --out DIR [--big-pages 1000] [--seed 4321]
    python -m docsearch_testkit agents --out DIR [--seed 12]
    python -m docsearch_testkit einvoices --out DIR [--seed 13] [--count 0]
    python -m docsearch_testkit contracts --out DIR [--seed 15] [--per-family 3] [--scans 1]
    python -m docsearch_testkit contracts --out DIR --gate [--seed 15] [--per-family 3]
    python -m docsearch_testkit invoice-pdfs --out DIR [--seed 19] [--per-family 3] [--scans 1]
    python -m docsearch_testkit invoice-pdfs --out DIR --gate [--seed 19] [--per-family 3]
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from docsearch.accuracy.golden import dump_golden
from docsearch_testkit.agent_corpus import SEED as AGENT_SEED
from docsearch_testkit.agent_corpus import generate_agent_corpus
from docsearch_testkit.contract_gen import DEFAULT_SEED as CONTRACT_SEED
from docsearch_testkit.contract_gen import DEFAULT_SPLITS, ContractSet, generate_contracts
from docsearch_testkit.edge_cases import BIG_PAGES, SET_C_SEED, generate_set_c
from docsearch_testkit.einvoice_gen import DEFAULT_SEED as EINVOICE_SEED
from docsearch_testkit.einvoice_gen import generate_einvoices
from docsearch_testkit.field_truth import Split
from docsearch_testkit.golden_gen import build_golden
from docsearch_testkit.harness_demo import as_expected, run_demo, summary_line
from docsearch_testkit.invoice_gen import DEFAULT_SEED as INVOICE_SEED
from docsearch_testkit.invoice_gen import DEFAULT_SPLITS as INVOICE_SPLITS
from docsearch_testkit.invoice_gen import generate_invoices
from docsearch_testkit.pdf_gen import generate_set_a
from docsearch_testkit.scan_gen import generate_scans
from docsearch_testkit.truth import read_truth

DEFAULT_PROFILES = "clean_300,office_scan,poor_fax,phone_photo"


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser; subcommands for other sets are added by later tasks."""
    parser = argparse.ArgumentParser(prog="docsearch_testkit", description=__doc__)
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")
    set_a = commands.add_parser("a", help="generate set A: text PDFs with ground truth")
    set_a.add_argument("--out", type=Path, required=True, help="output folder")
    set_a.add_argument("--count", type=int, default=60, help="number of documents")
    set_a.add_argument("--seed", type=int, default=1234, help="random seed")
    scans = commands.add_parser("scans", help="generate fake scans of set A (image-only PDFs)")
    scans.add_argument("--set-a", type=Path, required=True, help="set A folder")
    scans.add_argument("--out", type=Path, required=True, help="output folder")
    scans.add_argument("--profiles", default=DEFAULT_PROFILES, help="comma-separated profile names")
    scans.add_argument("--seed", type=int, default=99, help="random seed")
    golden = commands.add_parser("golden", help="generate the golden query list for set A")
    golden.add_argument("--set-a", type=Path, required=True, help="set A folder")
    golden.add_argument("--out", type=Path, required=True, help="output TOML file")
    golden.add_argument("--seed", type=int, default=7, help="random seed")
    demo = commands.add_parser("demo", help="run the accuracy harness end to end (M0-T11)")
    demo.add_argument("--work", type=Path, required=True, help="work folder: set A and golden")
    demo.add_argument("--out", type=Path, required=True, help="report folder")
    demo.add_argument("--count", type=int, default=60, help="documents in set A if generated")
    edge = commands.add_parser("c", help="generate set C: edge-case files (M3-T12)")
    edge.add_argument("--out", type=Path, required=True, help="output folder")
    edge.add_argument("--big-pages", type=int, default=BIG_PAGES, help="pages of the big file")
    edge.add_argument("--seed", type=int, default=SET_C_SEED, help="random seed")
    agents = commands.add_parser("agents", help="generate the agent corpora (M12-T07)")
    agents.add_argument("--out", type=Path, required=True, help="output folder")
    agents.add_argument("--seed", type=int, default=AGENT_SEED, help="random seed")
    einvoices = commands.add_parser("einvoices", help="generate the synthetic e-invoices (M13-T02)")
    einvoices.add_argument("--out", type=Path, required=True, help="output folder")
    einvoices.add_argument("--seed", type=int, default=EINVOICE_SEED, help="random seed")
    einvoices.add_argument("--count", type=int, default=0, help="bulk good invoices")
    contracts = commands.add_parser("contracts", help="generate the synthetic contracts (M15-T02)")
    contracts.add_argument("--out", type=Path, required=True, help="output folder")
    contracts.add_argument("--seed", type=int, default=CONTRACT_SEED, help="random seed")
    contracts.add_argument("--per-family", type=int, default=3, help="documents per family")
    contracts.add_argument("--scans", type=int, default=1, help="scanned documents per family")
    contracts.add_argument(
        "--gate", action="store_true", help="write the gate set only (M15-T21), not the others"
    )
    invoices = commands.add_parser("invoice-pdfs", help="generate the synthetic invoices (M15-T19)")
    invoices.add_argument("--out", type=Path, required=True, help="output folder")
    invoices.add_argument("--seed", type=int, default=INVOICE_SEED, help="random seed")
    invoices.add_argument("--per-family", type=int, default=3, help="documents per family")
    invoices.add_argument("--scans", type=int, default=1, help="scanned documents per family")
    invoices.add_argument(
        "--gate", action="store_true", help="write the invoice gate set only (M15-T19)"
    )
    return parser


def _run_set_a(args: argparse.Namespace) -> int:
    paths = generate_set_a(args.out, count=args.count, seed=args.seed)
    pages = sum(len(read_truth(path).units) for path in paths)
    print(f"generated {len(paths)} files, {pages} pages")
    return 0


def _run_scans(args: argparse.Namespace) -> int:
    names = [name.strip() for name in args.profiles.split(",") if name.strip()]
    try:
        paths = generate_scans(args.set_a, args.out, names, seed=args.seed)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"generated {len(paths)} scanned files")
    return 0


def _run_golden(args: argparse.Namespace) -> int:
    queries = build_golden(args.set_a, seed=args.seed)
    dump_golden(queries, args.out)
    print(f"wrote {len(queries)} queries")
    return 0


def _run_demo(args: argparse.Namespace) -> int:
    results = run_demo(args.work, args.out, count=args.count)
    for name, verdicts in results.items():
        print(summary_line(name, verdicts))
    return 0 if all(as_expected(name, v) for name, v in results.items()) else 1


def _run_set_c(args: argparse.Namespace) -> int:
    try:
        cases = generate_set_c(args.out, seed=args.seed, big_pages=args.big_pages)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    failed = sum(1 for case in cases if case.expected == "failed")
    print(f"generated {len(cases)} edge-case files ({failed} expected to fail)")
    return 0


def _run_agents(args: argparse.Namespace) -> int:
    result = generate_agent_corpus(args.out, seed=args.seed)
    print(f"generated {len(result.files)} files, {len(result.markers)} markers")
    return 0


def _run_einvoices(args: argparse.Namespace) -> int:
    try:
        result = generate_einvoices(args.out, seed=args.seed, count=args.count)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    good = result.count("good") + result.count("bulk")
    broken = result.count("broken")
    bad = result.count("bad")
    print(f"generated {len(result.files)} files ({good} good, {broken} broken, {bad} bad)")
    return 0


def _run_contracts(args: argparse.Namespace) -> int:
    splits = (Split.GATE,) if args.gate else DEFAULT_SPLITS
    try:
        result = generate_contracts(
            args.out,
            seed=args.seed,
            per_family=args.per_family,
            scans_per_family=args.scans,
            splits=splits,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.gate:
        print(f"generated {len(result.files)} gate files")
        return 0
    tuning, held, look = _contract_tally(result)
    print(
        f"generated {len(result.files)} files ({tuning} tuning, {held} held out, "
        f"{look} look-alikes)"
    )
    return 0


def _contract_tally(result: ContractSet) -> tuple[int, int, int]:
    """Files of tuning contracts, of held-out contracts and of look-alikes (they add up)."""
    contracts = [item for item in result.files if item.doc_type is not None]
    tuning = sum(1 for item in contracts if item.split is Split.TUNING)
    look = sum(1 for item in result.files if item.doc_type is None)
    return tuning, len(contracts) - tuning, look


def _run_invoice_pdfs(args: argparse.Namespace) -> int:
    splits = (Split.GATE,) if args.gate else INVOICE_SPLITS
    try:
        result = generate_invoices(
            args.out,
            seed=args.seed,
            per_family=args.per_family,
            scans_per_family=args.scans,
            splits=splits,
        )
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.gate:
        print(f"generated {len(result.files)} gate files")
        return 0
    tuning, held, look = _contract_tally(result)
    print(
        f"generated {len(result.files)} files ({tuning} tuning, {held} held out, "
        f"{look} look-alikes)"
    )
    return 0


_HANDLERS: dict[str, Callable[[argparse.Namespace], int]] = {
    "a": _run_set_a,
    "scans": _run_scans,
    "golden": _run_golden,
    "demo": _run_demo,
    "c": _run_set_c,
    "agents": _run_agents,
    "einvoices": _run_einvoices,
    "contracts": _run_contracts,
    "invoice-pdfs": _run_invoice_pdfs,
}


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)
    handler = _HANDLERS.get(args.command)
    if handler is None:
        parser.print_help()
        return 2
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
