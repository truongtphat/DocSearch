"""Generator of the synthetic e-invoice set for M13-T02 (reader, checks, indexing and accuracy).

``generate_einvoices(out_dir, seed=13, count=0)`` writes four folders under ``out_dir``:
``good/`` (twelve named invoices that break no rule), ``broken/`` (ten invoices, each breaking
exactly one rule), ``bad/`` (ten hostile or bad files) and ``bulk/`` (``count`` good invoices).
Every XML file has a ``<name>.xml.truth.json`` sidecar; every invoice also has ``<name>.pdf``.
``einvoice_set.json`` at the root lists all files. Same seed, same bytes. All data is fictional;
valid tax codes exist only in this output folder.
"""

from __future__ import annotations

import json
import random
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from docsearch_testkit.einvoice_bad import BadFile, bad_files
from docsearch_testkit.einvoice_cases import Case, broken_cases, bulk_cases, good_cases
from docsearch_testkit.einvoice_pdf import invoice_pdf_bytes
from docsearch_testkit.einvoice_truth import TruthEntry, write_truth
from docsearch_testkit.einvoice_xml import build_xml_bytes

DEFAULT_SEED: Final = 13
SET_FILE: Final = "einvoice_set.json"
INVOICE: Final = "invoice"
GROUPS: Final = ("good", "broken", "bad", "bulk")


@dataclass(frozen=True, slots=True)
class EInvoiceFile:
    """One XML file of the set: its path relative to the root, group and expected outcome."""

    path: str
    group: str
    expected: str
    expected_flags: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class EInvoiceSet:
    """The result of a run: the root folder, the seed and every file."""

    root: Path
    seed: int
    files: tuple[EInvoiceFile, ...]

    def count(self, group: str) -> int:
        """Number of XML files in ``group`` (good, broken, bad or bulk)."""
        return sum(1 for item in self.files if item.group == group)


def _write_case(root: Path, case: Case) -> EInvoiceFile:
    folder = root / case.group
    folder.mkdir(parents=True, exist_ok=True)
    xml_name = f"{case.name}.xml"
    (folder / xml_name).write_bytes(build_xml_bytes(case.invoice, case.layout))
    pdf_name = f"{case.name}.pdf"
    (folder / pdf_name).write_bytes(invoice_pdf_bytes(case.invoice))
    entry = TruthEntry(xml_name, INVOICE, case.flags, case.invoice, pdf_name)
    write_truth(folder, entry)
    return EInvoiceFile(f"{case.group}/{xml_name}", case.group, INVOICE, case.flags)


def _write_bad(root: Path, bad: BadFile) -> EInvoiceFile:
    folder = root / "bad"
    folder.mkdir(parents=True, exist_ok=True)
    xml_name = f"{bad.name}.xml"
    (folder / xml_name).write_bytes(bad.data)
    write_truth(folder, TruthEntry(xml_name, bad.expected, (), None, None))
    return EInvoiceFile(f"bad/{xml_name}", "bad", bad.expected, ())


def _write_index(root: Path, seed: int, files: Iterable[EInvoiceFile]) -> None:
    data = {
        "seed": seed,
        "files": [
            {
                "path": item.path,
                "group": item.group,
                "expected": item.expected,
                "expected_flags": list(item.expected_flags),
            }
            for item in files
        ],
    }
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    (root / SET_FILE).write_bytes(text.encode("utf-8"))


def generate_einvoices(out_dir: Path, *, seed: int = DEFAULT_SEED, count: int = 0) -> EInvoiceSet:
    """Write the whole set under ``out_dir`` and return what was written.

    Existing files of the same names are overwritten. ``count`` must not be negative.
    """
    if count < 0:
        raise ValueError("count must not be negative")
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    good = good_cases(rng)
    broken = broken_cases(rng)
    bulk = bulk_cases(rng, count)
    bad = bad_files(build_xml_bytes(good[0].invoice, good[0].layout))
    files = [_write_case(out_dir, case) for case in (*good, *broken, *bulk)]
    files += [_write_bad(out_dir, item) for item in bad]
    _write_index(out_dir, seed, files)
    return EInvoiceSet(root=out_dir, seed=seed, files=tuple(files))
