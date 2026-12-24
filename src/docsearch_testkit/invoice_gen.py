"""Writes the synthetic invoice set (M15-T19): text PDFs and scans, each with a fields sidecar.

``generate_invoices(out_dir, seed=19, per_family=3, scans_per_family=1)`` writes, per family and
document number ``NN``: ``<split>/<family>_NN.pdf`` (a text layer) and, for the first
``scans_per_family`` documents, an image-only copy ``<split>/scans/<family>_NN__<profile>.pdf``.
Every document has a ``.fields.json`` sidecar (``field_truth``); ``invoice_set.json`` at the root
lists every file. Tuning and held-out families are written by default; the gate families
(M15-T19) only when ``splits`` names ``Split.GATE``. Each document has its own
``random.Random("seed:family:NN")``, so adding a family does not change the others. Same seed,
same bytes. Content is never logged.
"""

from __future__ import annotations

import random
import zlib
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from docsearch.domain.document_fields import RecordSource
from docsearch_testkit.contract_gen import (
    DEFAULT_PROFILES,
    SCAN_FOLDER,
    ContractFile,
    ContractSet,
    check_args,
    load_scan_profiles,
    write_set_file,
)
from docsearch_testkit.field_truth import FieldTruth, Split, write_fields
from docsearch_testkit.invoice_content import InvoiceDraft, InvoiceFamily
from docsearch_testkit.invoice_gate import GATE_INVOICES
from docsearch_testkit.invoice_held_out import HELD_OUT_INVOICES
from docsearch_testkit.invoice_layouts import TUNING_INVOICES
from docsearch_testkit.invoice_layouts_more import MORE_INVOICES
from docsearch_testkit.invoice_layouts_third import MOVED_INVOICES
from docsearch_testkit.invoice_look_alikes import TUNING_INVOICE_LOOK_ALIKES
from docsearch_testkit.invoice_page import pages_pdf
from docsearch_testkit.invoice_real_families import REAL_FAMILIES, real_names
from docsearch_testkit.scan_copy import make_scan
from docsearch_testkit.scan_gen import Profile

DEFAULT_SEED: Final = 19
INVOICE_SET_FILE: Final = "invoice_set.json"
DEFAULT_SPLITS: Final[tuple[Split, ...]] = (Split.TUNING, Split.HELD_OUT)
# Tuning, then the families moved from held out (same place as before), then the gate, then the
# newest held-out families, then the realistic tuning families of M15-T32: a family's documents
# never depend on the others, and the scan profile of each family follows its place in this list,
# so the order must not change.
ALL_INVOICE_FAMILIES: Final[tuple[InvoiceFamily, ...]] = (
    *TUNING_INVOICES,
    *MORE_INVOICES,
    *TUNING_INVOICE_LOOK_ALIKES,
    *MOVED_INVOICES,
    *GATE_INVOICES,
    *HELD_OUT_INVOICES,
    *REAL_FAMILIES,
)
# Families of the first held-out set that print a value before its label or carry the title of
# another paper: they stay in the set, but no target counts them (M15-T32).
# - ho_value_first: each value is printed before its label, after a bar (value first, label last).
# - ho_ledger_column: carries the title of another paper, "BẢNG KÊ HÓA ĐƠN" (a list of invoices).
# - ho_grid_two_pages: carries the title of another paper, "CHỨNG TỪ BÁN HÀNG" (a sales voucher).
NOT_LIKE_REAL: Final[tuple[str, ...]] = ("ho_value_first", "ho_ledger_column", "ho_grid_two_pages")
# The families moved from held out to tuning in M15-T31 (but NOT_LIKE_REAL) and the realistic
# families of M15-T32: the reader has not learned them yet (M15-T30). Every test that reads all
# tuning invoices leaves these names out, and NOT_LIKE_REAL too. M15-T30 empties it.
NOT_LEARNED_YET: Final[tuple[str, ...]] = (
    *(family.name for family in MOVED_INVOICES if family.name not in NOT_LIKE_REAL),
    *real_names(),
)
# What the target tests leave out: the families not learned yet and the unrealistic ones.
NOT_COUNTED: Final[tuple[str, ...]] = (*NOT_LEARNED_YET, *NOT_LIKE_REAL)


def generate_invoices(
    out_dir: Path,
    *,
    seed: int = DEFAULT_SEED,
    per_family: int = 3,
    scan_profiles: Sequence[str] = DEFAULT_PROFILES,
    scans_per_family: int = 1,
    splits: Sequence[Split] = DEFAULT_SPLITS,
) -> ContractSet:
    """Write the invoice set under ``out_dir`` and return what was written.

    ``scans_per_family`` documents of each family are scanned, cycling through
    ``scan_profiles``. Only the families of ``splits`` are written. Negative counts, unknown
    profiles and an empty profile or split list raise ``ValueError``.
    """
    check_args(per_family, scans_per_family, scan_profiles, splits)
    profiles = load_scan_profiles(scan_profiles)
    out_dir.mkdir(parents=True, exist_ok=True)
    entries: list[ContractFile] = []
    for number, family in enumerate(ALL_INVOICE_FAMILIES):
        if family.split not in splits:
            continue
        for n in range(per_family):
            profile = profiles[(number + n) % len(profiles)] if n < scans_per_family else None
            entries += _write_one(out_dir, family, seed, n, profile)
    files = tuple(sorted(entries, key=lambda item: item.path))
    write_set_file(out_dir / INVOICE_SET_FILE, seed, files)
    return ContractSet(root=out_dir, seed=seed, files=files)


def _write_one(
    out_dir: Path, family: InvoiceFamily, seed: int, n: int, profile: Profile | None
) -> list[ContractFile]:
    """Draw document ``n`` of ``family``, write its PDF and, when asked, its scan."""
    draft = family.draft(random.Random(f"{seed}:{family.name}:{n}"))
    stem = f"{family.name}_{n:02d}"
    folder = out_dir / family.split.value
    folder.mkdir(parents=True, exist_ok=True)
    pdf = folder / f"{stem}.pdf"
    pdf.write_bytes(pages_pdf(draft.pages))
    written = [_record(out_dir, pdf, draft, RecordSource.TEXT)]
    if profile is not None:
        scan_doc = folder / SCAN_FOLDER / f"{stem}__{profile.name}.pdf"
        doc_seed = zlib.crc32(f"{seed}:{family.name}:{n}".encode())
        make_scan(pdf, scan_doc, _page_texts(draft), profile, doc_seed)
        written.append(_record(out_dir, scan_doc, draft, RecordSource.SCAN))
    return written


def _page_texts(draft: InvoiceDraft) -> list[str]:
    """The text of each page, its placed texts joined by newlines (the truth of a scan)."""
    return ["\n".join(placed.text for placed in page.texts) for page in draft.pages]


def _record(out_dir: Path, doc: Path, draft: InvoiceDraft, source: RecordSource) -> ContractFile:
    """Write the fields sidecar of ``doc`` and return its entry for the set file."""
    rel = doc.relative_to(out_dir).as_posix()
    truth = FieldTruth(
        file=rel,
        doc_type=draft.doc_type,
        family=draft.family,
        split=draft.split,
        source=source,
        fields=draft.fields(),
    )
    write_fields(doc, truth)
    return ContractFile(rel, draft.family, draft.split, source, draft.doc_type)
