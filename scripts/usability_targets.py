"""Print the five usability targets for a seed (M5-T12). Standard library only.

The targets come from the ground-truth sidecars of synthetic set A, never from real data.
If the set for the seed is missing, it is generated with the test-data generator
(``docsearch_testkit a``) using the project virtual environment, then read back.

Usage::

    py -3 scripts/usability_targets.py --seed 1
    py -3 scripts/usability_targets.py --seed 1 --work DIR --count 60 --python PATH

Output: exactly five lines, one per task (1 invoice number, 2 company name, 3 amount,
4 date, 5 page to open). Exit codes: 0 ok, 1 generator failed, 3 no suitable target
or no generator python.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORK = ROOT / "tests" / ".generated" / "usability"
DEFAULT_PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
DEFAULT_SEED = 1234
DEFAULT_COUNT = 60
TRUTH_SUFFIX = ".truth.json"
CONTRACT_MARK = "HỢP ĐỒNG"
EXIT_GENERATOR_FAILED = 1
EXIT_NO_TARGET = 3

INVOICE_RE = re.compile(r"Số hóa đơn: (\d{7})")
COMPANY_RE = re.compile(r"Bên B: (.+)")
AMOUNT_RE = re.compile(r"Tổng tiền thanh toán: ([\d.,]+(?: đ| VNĐ)?)")
DATE_RE = re.compile(r"Ngày lập: (\d{2}/\d{2}/\d{4})")


@dataclass(frozen=True)
class Unit:
    """Exact text of one page of one synthetic file."""

    file: str
    number: int
    text: str


@dataclass(frozen=True)
class Target:
    """One usability task: the query to type and where the hit must be."""

    task: int
    label: str
    query: str
    file: str
    page: int
    other_files: int = 0  # other files that contain the same query (company names only)

    def line(self) -> str:
        """Return the one-line printed form of the target."""
        text = (
            f"{self.task} {self.label} | query: {self.query} | file: {self.file} | page {self.page}"
        )
        if self.other_files:
            text += f" | also in {self.other_files} other file(s)"
        return text


def _exact_pattern(value: str) -> re.Pattern[str]:
    """Match ``value`` only as a whole token (no letter or digit on either side)."""
    return re.compile(r"(?<!\w)" + re.escape(value) + r"(?!\w)")


def _unique_hit(units: Sequence[Unit], value: str) -> bool:
    """True when ``value`` occurs on exactly one page of the whole set."""
    pattern = _exact_pattern(value)
    return sum(1 for unit in units if pattern.search(unit.text)) == 1


def _first_unique(
    units: Sequence[Unit],
    pattern: re.Pattern[str],
    *,
    min_page: int = 1,
    skip: str = "",
    exclude: frozenset[str] = frozenset(),
) -> tuple[Unit, str] | None:
    """Return the first page (in set order) whose match of ``pattern`` is unique in the set.

    Pages of files in ``exclude`` are skipped, so each task uses a different document.
    """
    for unit in units:
        if unit.number < min_page or unit.file in exclude:
            continue
        for match in pattern.finditer(unit.text):
            value = match.group(1)
            if value != skip and _unique_hit(units, value):
                return unit, value
    return None


def _require(found: tuple[Unit, str] | None, label: str) -> tuple[Unit, str]:
    if found is None:
        raise LookupError(f"no unique {label} in the generated set")
    return found


def _contract_company(units: Sequence[Unit]) -> Target:
    """Pick the first company named as party B on a contract page.

    Company names are drawn from a short list, so one name can appear in several files;
    the target then records how many other files carry it, and any of them is a correct hit.
    """
    for unit in units:
        if CONTRACT_MARK not in unit.text:
            continue
        for match in COMPANY_RE.finditer(unit.text):
            name = match.group(1)
            pattern = _exact_pattern(name)
            files = {other.file for other in units if pattern.search(other.text)}
            return Target(
                2,
                "find a contract by company name",
                name,
                unit.file,
                unit.number,
                other_files=len(files) - 1,
            )
    raise LookupError("no contract with a party B company in the generated set")


def select_targets(units: Sequence[Unit]) -> list[Target]:
    """Pick the five targets from the set's pages. Pure: same units, same targets.

    Queries 1, 3, 4 and 5 occur on exactly one page, so a hit in the app is unambiguous; the
    five tasks use five different files.
    Units are expected in sorted (file, page) order.
    """
    invoice_unit, invoice = _require(_first_unique(units, INVOICE_RE), "invoice number")
    company = _contract_company(units)
    used = frozenset({invoice_unit.file, company.file})
    amount_unit, amount = _require(
        _first_unique(units, AMOUNT_RE, exclude=used), "amount in another file"
    )
    used = used | {amount_unit.file}
    date_unit, date = _require(_first_unique(units, DATE_RE, exclude=used), "date in another file")
    used = used | {date_unit.file}
    later_unit, later_invoice = _require(
        _first_unique(units, INVOICE_RE, min_page=2, skip=invoice, exclude=used),
        "invoice on page 2 or later in another file",
    )
    return [
        Target(1, "find an invoice by its number", invoice, invoice_unit.file, invoice_unit.number),
        company,
        Target(3, "find a document by an amount", amount, amount_unit.file, amount_unit.number),
        Target(4, "find a document by a date", date, date_unit.file, date_unit.number),
        Target(
            5,
            "open the page that contains the hit",
            later_invoice,
            later_unit.file,
            later_unit.number,
        ),
    ]


def load_units(set_dir: Path) -> list[Unit]:
    """Read every truth sidecar under ``set_dir`` into pages, sorted by file and page."""
    units: list[Unit] = []
    for sidecar in sorted(set_dir.rglob("*" + TRUTH_SUFFIX)):
        data = json.loads(sidecar.read_text(encoding="utf-8"))
        file = str(data["file"])
        for unit in data["units"]:
            units.append(Unit(file=file, number=int(unit["number"]), text=str(unit["text"])))
    return sorted(units, key=lambda unit: (unit.file, unit.number))


def _has_truth(set_dir: Path) -> bool:
    return any(set_dir.rglob("*" + TRUTH_SUFFIX))


def ensure_set(work: Path, seed: int, count: int, python: Path) -> Path:
    """Return the set A folder for ``seed``; generate it when missing, remove it on failure."""
    set_dir = work / f"seed-{seed}-n{count}"
    if _has_truth(set_dir):
        return set_dir
    command = [
        str(python),
        "-m",
        "docsearch_testkit",
        "a",
        "--out",
        str(set_dir),
        "--count",
        str(count),
        "--seed",
        str(seed),
    ]
    completed = subprocess.run(command, cwd=ROOT, check=False, capture_output=True, text=True)
    if completed.returncode != 0:
        shutil.rmtree(set_dir, ignore_errors=True)
        raise RuntimeError(f"test-data generator failed with exit code {completed.returncode}")
    return set_dir


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line parser."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="set A seed")
    parser.add_argument("--count", type=int, default=DEFAULT_COUNT, help="documents in set A")
    parser.add_argument("--work", type=Path, default=DEFAULT_WORK, help="folder for generated sets")
    parser.add_argument(
        "--python", type=Path, default=DEFAULT_PYTHON, help="python with docsearch_testkit"
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the script and return the exit code."""
    args = build_parser().parse_args(argv)
    if not args.python.exists():
        print(f"error: generator python not found: {args.python}", file=sys.stderr)
        return EXIT_NO_TARGET
    try:
        set_dir = ensure_set(args.work, args.seed, args.count, args.python)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_GENERATOR_FAILED
    try:
        targets = select_targets(load_units(set_dir))
    except LookupError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_NO_TARGET
    output = "".join(target.line() + "\n" for target in targets)
    sys.stdout.buffer.write(output.encode("utf-8"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
