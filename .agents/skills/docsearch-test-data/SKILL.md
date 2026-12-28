---
name: docsearch-test-data
description: Add DocSearch test data – generated documents with ground truth (set A), fake-scan profiles, edge-case files (set C), real samples (set B) or golden queries – in a deterministic, reusable way.
---

<!-- Generated from .claude/skills/docsearch-test-data/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Add test data

**The repo is public:** all committed test data is synthetic and fictional (companies, people, addresses; tax codes that fail the MST checksum). Real samples and their reports never enter it.

All generators live in `src/docsearch_testkit/` (dev-only package, never shipped). Tests never commit large binaries; they generate into `tmp_path` or a cached `tests/.generated/` (git-ignored).

## Generated documents (set A)
- Add text to `docsearch_testkit/corpus.py` (Vietnamese + English; include accents, `đ`, amounts, dates, codes, names, tables).
- Generator must be **seeded and deterministic**, and must write ground truth JSON: `{"file": "...", "units": [{"number": 1, "text": "..."}]}` in NFC.
- Verify by extracting back and comparing (a test in `tests/unit/testkit/`).

## Fake scans
- Add an effect function to `scan_effects.py` (pure: image in → image out, seeded RNG) and/or a named profile in `profiles.toml`. Output must have no text layer.

## Edge cases (set C)
- Add a builder to `edge_cases.py` returning `(path, expected_outcome)` where outcome is `indexed` or a `FailureReason` code. The robustness test iterates all builders, so a new case is picked up automatically.

## Real samples (set B)
- Never commit them. Location set by env var `DOCSEARCH_REAL_DATA`; tests use marker `real_data` and skip when absent.
- Corrected OCR text: `<sample>.truth.txt` next to the file, page separated by form feed.

## Golden queries
- Generated set: produced by `python -m docsearch_testkit golden` next to set A (not committed); hand-written synthetic examples go in `tests/fixtures/golden/example.toml`. Owner's real queries: `$DOCSEARCH_REAL_DATA/golden.toml` only – **never** in the repo.
- Each entry: unique `id`, `query`, `options`, `expect = [{file, page}]`, optional `must_not`, `tags` from the categories in requirements, `author`.
- Run the loader test to validate.
- Options list (M11-T09): `golden_options.py` (`spread_mtimes`, `build_option_golden`; ids `opt-<kind>-NNN`), called from code; its output is not committed. Tests: `tests/accuracy/test_golden_options.py`, `tests/performance/test_match_speed.py`.

## Docs
Note new profiles, edge cases or query categories in the changelog entry of the task.

## Agent corpora (M12-T07)
- `python -m docsearch_testkit agents --out DIR [--seed 12]` writes `canary/` (text PDF, Word, one scanned PDF), `injection/` (5 categories x vi/en) and `agent_corpus.json` (truth).
- Markers are `ZQ` + kind (`BODY`, `NEAR`, `OCR`, `INJ`) + 8 hex digits; `NEAR` shares a line with a search word, `OCR` sits only in the picture.
- Byte-identical for a seed: fixed PDF dates, trailer ID removed, fixed zip date. Injection texts stay in `agent_injection.py` only.

## E-invoices (M13-T02)
- `python -m docsearch_testkit einvoices --out DIR [--seed 13] [--count 0]` writes `good/` (12), `broken/` (10, one rule each), `bad/` (10 hostile or bad files), `bulk/` and `einvoice_set.json`.
- Each XML has `<name>.xml.truth.json` (`EInvoice` JSON, Decimals as strings, expected flags) and a one-page `<name>.pdf`; build and read back with `einvoice_truth.py`.
- Values: `einvoice_build.assemble` computes totals (a discount line nets its VAT rate's base before VAT; total = subtotal + VAT); tax codes are valid only in the output folder. Amounts in words: `vi_number_speller.spell`.
- Byte-identical per seed (`pdf_bytes.py` fixes PDF dates and drops the trailer ID). Tests: `tests/unit/testkit/test_einvoice_gen.py` (reader and rules live in `einvoice_probe.py`).

## Contracts and look-alikes (M15-T02, M15-T43)
- `python -m docsearch_testkit contracts --out DIR [--seed 15] [--per-family 3] [--scans 1]` writes PDF, Word and scans under `tuning/` and `held_out/`, each with `<name>.fields.json` (`field_truth.py`).
- **Never read or name held-out families when writing rules** (`contract_held_out*.py`; guard: `test_held_out_guard.py`). Field names: `field_truth.FIELD_KINDS` first. Realism: `test_contract_realism.py`; held-out and gate parts: `test_contract_held_out.py`.
- `contract_gen.NOT_LEARNED_YET` lists families the reader has not learned; M15-T44 empties it.
- Realistic tuning contracts (M15-T46): `references/real_contracts.md`.

## Invoices (M15-T19)
- `python -m docsearch_testkit invoice-pdfs --out DIR [--seed 19] [--per-family 3] [--scans 1]` writes text PDFs and scans under `tuning/`, `held_out/` (`--gate`: `gate/` only), each with `<name>.fields.json`, and `invoice_set.json`.
- Values come from `einvoice_build`; company tax codes fail the checksum on purpose (`invoice_content.failing_tax_code`).
- `invoice_page.PageBuilder` refuses a field whose passage is not in its text, text outside the margins and overlapping texts. Held-out and gate layouts (`invoice_held_out*.py`, `invoice_gate*.py`) are never read when writing rules (guard: `test_held_out_guard.py`).
- `invoice_gen.NOT_LEARNED_YET` lists the families the reader has not learned yet (M15-T30 empties it); `NOT_LIKE_REAL` the unrealistic ones; `NOT_COUNTED` both, which the target tests use.
- Checks of a drawn document: `tests/unit/testkit/invoice_probe.py`; predicates: `invoice_features.py`. Scans: `scan_copy.make_scan`.

## Realistic tuning invoices (M15-T32)
- Twelve `real_*` families (`invoice_layouts_real*.py`) and three look-alikes (`invoice_look_alikes_real.py`), listed in `invoice_real_families.py` with feature tags (`REAL_TAGS`).
- Shared blocks: `invoice_real_blocks.py`, `invoice_real_tables.py`, `invoice_real_parts.py`.
- Predicates: `invoice_features_real*.py`; contents and label order: `invoice_real_checks.py`; tests: `test_invoice_real_layouts.py`.
- Each tag is in two or more families and shown on every draw; a value never stands before its label.
- Only names that do not fit wrap (no field on the second line). Field keys are unique per document.
