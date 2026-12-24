---
name: docsearch-test-data
description: Add DocSearch test data – generated documents with ground truth (set A), fake-scan profiles, edge-case files (set C), real samples (set B) or golden queries – in a deterministic, reusable way.
---

<!-- Generated from .claude/skills/docsearch-test-data/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Add test data

**The repo is public:** all committed test data is synthetic and fictional (companies, people, addresses; tax codes that fail the MST checksum). Real samples, real queries and their reports never enter the repo.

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
- Options list (M11-T09): `src/docsearch_testkit/golden_options.py`, a second generator for set A. `spread_mtimes(root, start=, step_days=)` sets each generated document's modified time (file i gets `start + i*step_days` at 12:00 local, with `os.utime`, only under the root) and returns `{relative path: day}`; `build_option_golden(root, days, seed=11)` writes ids `opt-<kind>-NNN` for kinds `any`, `phrase`, `prefix`, `contains` (`options.match`), `date` (a whole word plus `date:YYYY-MM-DD..YYYY-MM-DD`) and `browse` (`type:pdf date:<range>` and `date:<YYYY-MM>`, file-level locations). It reuses `golden_gen` helpers (`load_pages`, `search_pages`, `body_lines`, `phrase_lines`, `fold`); expectations come from the truth sidecars. It is called from code, not from the `golden` CLI command, and its output is not committed. Tests: `tests/accuracy/test_golden_options.py`, speed `tests/performance/test_match_speed.py`.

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

## Contracts and look-alikes (M15-T02)
- `python -m docsearch_testkit contracts --out DIR [--seed 15] [--per-family 3] [--scans 1]` writes PDF, Word and scans under `tuning/` and `held_out/`, each with `<name>.fields.json` (`field_truth.py`).
- **Never read or name the held-out families when writing rules** (`contract_held_out*.py`; guard: `test_held_out_guard.py`). New field names go in `field_truth.FIELD_KINDS` first. Realism rules: `test_contract_realism.py`.

## Invoices (M15-T19)
- `python -m docsearch_testkit invoice-pdfs --out DIR [--seed 19] [--per-family 3] [--scans 1]` writes text PDFs and scans under `tuning/`, `held_out/` (`--gate`: `gate/` only), each with `<name>.fields.json`, and `invoice_set.json`.
- Values come from `einvoice_build` (names, items, `assemble`, words); company tax codes fail the checksum on purpose (`invoice_content.failing_tax_code`).
- Layouts: `invoice_page.PageBuilder` refuses a field whose passage is not in its text, text outside the margins and overlapping texts; `invoice_layouts_draw.Look` configures the tuning looks (feature tags in `invoice_layouts.py`). Held-out and gate layouts are written by hand in `invoice_held_out*.py` and `invoice_gate*.py`: never read them when writing rules (guard: `test_held_out_guard.py`). M15-T31: the first held-out set is tuning now (`invoice_layouts_third/fourth.py`); `invoice_gen.NOT_LEARNED_YET` lists it until M15-T30 empties it.
- Checks of a drawn document: `tests/unit/testkit/invoice_probe.py`; feature predicates: `invoice_features.py`. Scans are made with `scan_copy.make_scan`, shared with the contract set.
