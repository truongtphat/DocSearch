# M2 – Core search (text PDFs)

**Goal:** index text PDFs per page into SQLite FTS5 with Vietnamese-aware, accent-insensitive search, incremental updates, and `index` / `search` / `open` commands.
**Gate:** 100% text accuracy and 100% recall on text PDFs in the golden list; normalizer unit tests pass.
**Status:** Done (2026-12-04)

## Tasks

- [x] **M2-T01 · Database layer and migrations**
  - **Files:** `src/docsearch/index/{db,migrate}.py`, `src/docsearch/index/migrations/0001_initial.sql`, `tests/unit/index/`
  - **Depends on:** M0-T04
  - **Do:** connection factory with pragmas (architecture §4); forward-only migrations tracked by `user_version`; initial schema: `roots, files, pages, pages_fts, pages_exact, removed_files, failures, runs`.
  - **Done when:** fresh DB migrates; re-running is a no-op; schema documented in architecture §4.
  - **Result:** 2026-12-03 – index/db.py, index/migrate.py, migration 0001 (8 tables, FTS5 + triggers); 34 tests; D-022.

- [x] **M2-T02 · Repositories and unit of work**
  - **Files:** `src/docsearch/index/{repositories,unit_of_work}.py`
  - **Depends on:** M2-T01
  - **Do:** `FileRepository`, `PageRepository`, `RemovedFileRepository`, `FailureRepository`, `RunRepository`; `UnitOfWork` context manager = one transaction per file. All SQL lives here; returns domain objects.
  - **Done when:** tests prove rollback on exception leaves no partial pages.
  - **Result:** 2026-12-04 – Repositories + UnitOfWork (index/repositories, bookkeeping, codec, unit_of_work); rollback tests; D-023; 0 fix rounds.

- [x] **M2-T03 · Language packs and normalizer**
  - **Files:** `src/docsearch/text/languages/{base,__init__}.py`, `src/docsearch/text/languages/vi/__init__.py`, `src/docsearch/text/languages/en/__init__.py`, `src/docsearch/text/normalize.py`, `tests/unit/text/test_languages.py`, `tests/unit/text/test_normalize.py`
  - **Depends on:** M0-T02, M1-T06
  - **Do:** `LanguagePack` protocol + registry (architecture §3, §8); `vi` pack (`fold_map` đ/Đ→d, tesseract `vie`, legacy converters hook from M1-T06) and `en` pack (`eng`, empty fold map); startup validation (fold maps 1:1, no conflicts). Normalizer built from the enabled packs: `to_nfc()`, `normalize_for_search()` – offset-preserving (1 char → 1 char): NFC, lowercase, strip diacritics, apply pack fold maps; `normalize_query()`; `--exact` variant keeping accents. Replace the temporary `_fold` in `accuracy/metrics.py` with this normalizer (the testkit oracle stays independent on purpose).
  - **Done when:** tests cover NFC vs NFD input, all 134 Vietnamese accented letters, `đ`, mixed English, and a property test (hypothesis) that `len(out) == len(nfc(in))`; a fake third language pack registered in a test works without core changes; a non-1:1 fold map is rejected.
  - **Result:** 2026-12-04 – Language packs (vi, en), registry, offset-preserving Normalizer; metrics use it; D-024; 0 fix rounds.

- [x] **M2-T04 · Finance normalizers (amounts, dates, codes)**
  - **Files:** `src/docsearch/text/finance.py`, `tests/unit/text/test_finance.py`
  - **Depends on:** M2-T03
  - **Do:** generic engine driven by each enabled pack's `FinanceRules` (no hard-coded locale in `finance.py`); `vi` and `en` rules defined in their packs. Detect and emit canonical tokens: amounts (`1500000`, `1.500.000`, `1,500,000`, `1.500.000 đ` → `amt1500000`), dates (`15/03/2024`, `15-03-2024`, `15.03.2024`, `2024-03-15` → `d20240315`), codes (MST, invoice/contract numbers with spaces/dashes → compact form). Same functions used at index time (→ `extra_tokens`) and query time.
  - **Done when:** table-driven tests per format, including ambiguous cases (e.g. `1.500` – amount or decimal) documented as decisions.
  - **Result:** 2026-12-04 – FinanceTokenizer (text/finance.py) with per-pack FinanceRules for vi/en; D-025; 0 fix rounds.

- [x] **M2-T05 · Extractor protocol and registry**
  - **Files:** `src/docsearch/extractors/{base,__init__}.py`, `tests/extractors/test_registry.py`
  - **Depends on:** M0-T04
  - **Do:** `Extractor` protocol and registry as in architecture §3; resolution by sniffed `FileKind`; unknown kinds → `FailureReason.UNSUPPORTED`.
  - **Done when:** a fake plugin registered in a test is picked up without core changes.
  - **Result:** 2026-12-04 – ExtractorRegistry + Extractor protocol; D-026; 0 fix rounds.

- [x] **M2-T06 · PDF text extractor**
  - **Files:** `src/docsearch/extractors/pdf.py`, `tests/extractors/test_pdf.py`
  - **Depends on:** M2-T05, M1-T05
  - **Do:** skill `docsearch-extractor`. Per page with PyMuPDF, reading-order text, de-hyphenate line breaks, NFC; scanned pages yield `needs_ocr=True, text=None`; encrypted/corrupt raise typed errors; legacy-font flag from M1-T06.
  - **Done when:** 100% exact text vs ground truth on set A; edge cases raise the right errors.
  - **Result:** 2026-12-04 – PdfExtractor (extractors/pdf.py), text/linebreaks.py; set A text exact on 233 pages; D-027; 0 fix rounds.

- [x] **M2-T07 · Change detection**
  - **Files:** `src/docsearch/scanning/changes.py`, `tests/update/test_changes.py`
  - **Depends on:** M1-T03, M2-T02
  - **Do:** stream walker output against DB → events `New, Changed, Touched, Deleted, Moved, RootOffline`. Hash only when size/mtime differ or path is new. Moved = deleted path + new path with same hash (same run) or a `removed_files` hash match (≤ 30 days).
  - **Done when:** each row of the requirements "File changes" table has a test.
  - **Result:** 2026-12-04 – scanning/changes.py: New/Changed/Touched/Deleted/Moved/RootOffline events; 26 tests; D-028; 0 fix rounds.

- [x] **M2-T08 · Indexing service – pass 1**
  - **Files:** `src/docsearch/services/indexing.py`, `tests/integration/test_indexing_pass1.py`
  - **Depends on:** M2-T04, M2-T06, M2-T07
  - **Do:** apply events: extract → normalize → write per file in one unit of work; reuse removed-file text by hash; file read twice-stat check (changed while reading → retry next run); offline roots → mark files offline, never delete; failures recorded with reason; `runs` row with counts; purge `removed_files` older than 30 days; scanned pages queued as `ocr_pending` (queue built in M3).
  - **Done when:** integration tests for full and incremental runs; crash mid-run (killed process) leaves no half-indexed file.
  - **Result:** 2026-12-04 – IndexingService pass 1 (services/indexing*.py): per-file transactions, move reuse, offline safe, failures, runs row, purge, ocr_pending; 14 tests; D-029; 1 resume after stall.

- [x] **M2-T09 · Query parser and FTS builder**
  - **Files:** `src/docsearch/search/{query,fts}.py`, `tests/unit/search/`
  - **Depends on:** M2-T03, M2-T04
  - **Do:** plain words (implicit AND), optional `"phrases"`, filters (`folder`, `type`, year/date range); safe escaping of FTS5 syntax characters; expand finance tokens; choose table by mode (normal / exact / fuzzy later).
  - **Done when:** tests including hostile input (`"`, `*`, `NEAR`, `-`, `:`) never raise SQL errors.
  - **Result:** 2026-12-04 – search/query.py + search/fts.py: safe MATCH builder, filters, finance expansion; hostile-input tests; D-030; 0 fix rounds.

- [x] **M2-T10 · Search engine and service**
  - **Files:** `src/docsearch/search/engine.py`, `src/docsearch/services/search.py`, `src/docsearch/text/snippet.py`
  - **Depends on:** M2-T02, M2-T09
  - **Do:** BM25 ranking, pagination, filters; snippet built on `text_original` using offsets from `text_search` (1:1 mapping); hit carries file, page/section label, source (text/OCR) and confidence; total counts and elapsed time.
  - **Done when:** search < 0.2 s on 100k generated pages; highlight positions correct with accents.
  - **Result:** 2026-12-04 – SearchService + engine + snippets; BM25, filters, paging; 100k-page search under 0.2 s; D-031; 0 fix rounds.

- [x] **M2-T11 · `index`, `search`, `open` commands**
  - **Files:** `src/docsearch/cli/commands/{index_cmd,search_cmd,open_cmd}.py`, `src/docsearch/search/results_cache.py`, `src/docsearch/platform/opener.py`
  - **Depends on:** M2-T08, M2-T10
  - **Do:** skill `docsearch-cli-command`. Output matches the requirements example; `--folder --type --exact --page N`; `open N` uses last results cache and SumatraPDF `-page N` or default viewer; missing file → "moved or deleted, run index".
  - **Done when:** CLI tests; manual run on generated folder shown in changelog.
  - **Result:** 2026-12-04 – index/search/open commands + results cache + opener; e2e CLI test; D-032; 0 fix rounds.

- [x] **M2-T12 · Update scenario tests**
  - **Files:** `tests/update/test_scenarios.py`
  - **Depends on:** M2-T08
  - **Do:** new, updated, touched, deleted, renamed, moved across folders, moved out and back within 30 days, root offline (simulate by renaming root), locked file, `~$` temp file, file changed during read.
  - **Done when:** every scenario asserts DB state and search results; OCR is never re-run for moved files (spy on extractor).
  - **Result:** 2026-12-04 – 16 scenario tests on real services; fixed locked file aborting the run (D-033)

- [x] **M2-T13 · Golden list on text PDFs**
  - **Files:** `tests/accuracy/test_golden_text.py` (owner's real queries live outside the repo at `$DOCSEARCH_REAL_DATA/golden.toml` – never committed, D-008)
  - **Depends on:** M2-T10, M0-T10
  - **Do:** wire harness to `SearchService`; run generated list; run owner's real queries when present (`real_data` marker; reports to `reports/real/`).
  - **Done when:** 100% recall and page accuracy on text PDFs.
  - **Result:** 2026-12-04 – Generated golden list: 100% recall and page accuracy on text PDFs; finance dates/HĐ codes fixed (D-034); 1 fix round

- [x] **M2-T14 · Performance smoke test**
  - **Files:** `tests/performance/test_index_perf.py`, `src/docsearch_testkit/bulk_tree.py`
  - **Depends on:** M2-T08
  - **Do:** generate 5,000-file nested tree; measure index time, peak RSS (psutil sampling), DB size, unchanged re-run time (seconds), search latency p95.
  - **Done when:** peak < 1.5 GB, unchanged re-run < 30 s, search p95 < 0.2 s; numbers recorded in changelog.
  - **Result:** 2026-12-04 – 5,000 synthetic files: index 80.6 s, peak 75 MB, re-run 0.49 s, search p95 3.3 ms

- [x] **M2-T15 · Gate: core search**
  - **Depends on:** M2-T01 … M2-T14
  - **Do:** skill `docsearch-milestone-gate`; accuracy report saved to `reports/`.
  - **Done when:** gate criteria met; docs updated.
  - **Result:** 2026-12-04 – Gate passed: 100% recall and page accuracy on text PDFs; report reports/m2/accuracy-M2-2026-12-04.md

## Gate result (2026-12-04)

| Criterion | Measured | Pass |
| --- | --- | --- |
| All tasks M2-T01 … M2-T14 done | 14 of 14 ticked | yes |
| `scripts/check.ps1` | CHECK OK (1484 tests passed) | yes |
| Slow suites (`-m slow`) | 3 passed | yes |
| Recall on text PDFs, generated golden list (93 queries, 30 PDFs) | 100% | yes |
| Page accuracy | 100% | yes |
| Must-not hits / silent skips | 0 / 0 | yes |
| Normalizer unit tests (`tests/unit/text`) | 416 passed | yes |
| Peak memory while indexing 5,000 files (< 1.5 GB) | 75 MB | yes |
| Unchanged re-run (< 30 s) | 0.49 s | yes |
| Search p95 (< 0.2 s) | 3.3 ms | yes |

Reports: `reports/m2/accuracy-M2-2026-12-04.md` and `.json`. Not measured: the owner's real golden list (the `real_data` test skips until `DOCSEARCH_REAL_DATA` is set) – the real half of M2-T13 is still open on the owner (D-021).

**Retrospective.** (1) The accuracy report for a gate was produced by an ad-hoc script; a harness command that writes `reports/<M>/accuracy-<M>-<date>` from the generated list would remove that step (candidate for a later skill script). (2) The manifest check rejects a progress file listed in its own `## Files`; the implementer brief template should say so up front. (3) Skills checked against the code: no stale commands found.
