---
name: docsearch-test-data
description: Add DocSearch test data – generated documents with ground truth (set A), fake-scan profiles, edge-case files (set C), real samples (set B) or golden queries – in a deterministic, reusable way.
---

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

## Docs
Note new profiles, edge cases or query categories in the changelog entry of the task.
