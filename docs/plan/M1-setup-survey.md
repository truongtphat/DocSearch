# M1 – Setup and survey

**Goal:** configuration, CLI skeleton, a streaming folder walker, and a `survey` command that measures the real document set before OCR work is planned.
**Gate:** survey runs on the real folder; results set OCR priorities.
**Status:** Done (2026-12-03)

## Tasks

- [x] **M1-T01 · Configuration model and file**
  - **Files:** `src/docsearch/config/{settings,loader}.py`, `tests/unit/config/`
  - **Depends on:** M0-T03
  - **Do:** dataclass settings: roots, include/exclude globs, excluded folders, workers (2), OCR mode (index-only), DPI, tessdata model, document languages (`languages = ["vi", "en"]`, validated against the language-pack registry once M2-T03 exists; until then against `{"vi","en"}`), UI language (`ui_language = "vi"`), data dir. TOML load/validate/write with defaults; unknown keys warn, bad values raise `ConfigError` with the key name.
  - **Done when:** round-trip tests; invalid config gives a clear message.
  - **Result:** 2026-12-03 – 2026-12-03 – Settings/ClassifySettings dataclasses and TOML loader/writer in src/docsearch/config; 29 tests. Deviation: none.

- [x] **M1-T02 · CLI skeleton**
  - **Files:** `src/docsearch/cli/{app,output}.py`, `src/docsearch/cli/commands/config_cmd.py`, `src/docsearch/services/container.py`
  - **Depends on:** M1-T01
  - **Do:** Typer root app, entry point `docsearch`; global `--config`, `--verbose`, `--json`; `output.py` for tables/colours/exit codes; composition root building services from config. Commands `config init`, `config show`. Use skill `docsearch-cli-command`.
  - **Done when:** `docsearch --help` and `docsearch config show` work; CLI tests via `typer.testing.CliRunner`.
  - **Result:** 2026-12-03 – 2026-12-03 – Typer CLI skeleton, output helpers, container, config init/show; 20 tests. Deviation: extra cli/context.py to avoid circular import.

- [x] **M1-T03 · Streaming folder walker**
  - **Files:** `src/docsearch/scanning/walker.py`, `tests/unit/scanning/test_walker.py`
  - **Depends on:** M1-T01
  - **Do:** iterative `os.scandir` generator yielding `(path, size, mtime_ns)`; include/exclude globs; excluded folders; skip `~$*` and hidden/system temp; long paths; junction/symlink loop protection; permission errors yielded as events (never raised); root reachability check → `RootOfflineError`.
  - **Done when:** tests on a generated deep tree (unicode names, 300-char paths, denied folder, loops) pass; memory stays flat on 100k entries.
  - **Result:** 2026-12-03 – 2026-12-03 – streaming Walker with classify_os_error in scanning/walker.py; peak 1.0 MB on 50k files. Orchestrator fix: lock violations map to LOCKED.

- [x] **M1-T04 · File type sniffing**
  - **Files:** `src/docsearch/scanning/sniff.py`, `tests/unit/scanning/test_sniff.py`
  - **Depends on:** M0-T04
  - **Do:** magic bytes → `FileKind` (`%PDF`, ZIP+`word/document.xml`, OLE2 for .doc); mismatched extension → `FailureReason.FAKE_EXTENSION` or reclassify.
  - **Done when:** fake `.pdf` and renamed `.docx` cases tested.
  - **Result:** 2026-12-03 – 2026-12-03 – sniff() and kind_from_extension in scanning/sniff.py; 25 tests. Note: OLE2 renamed .docx is fake_extension.

- [x] **M1-T05 · PDF page classifier (text vs scanned)**
  - **Files:** `src/docsearch/extractors/pdf_classify.py`, `tests/extractors/test_pdf_classify.py`
  - **Depends on:** M0-T07, M1-T01
  - **Do:** per page: count extractable chars, image area coverage, invisible-text layer detection → `TEXT`, `SCANNED`, `MIXED`. Thresholds in config with documented defaults.
  - **Done when:** ≥ 99% correct on sets A (text) and A-scanned; mixed-page fixture handled.
  - **Result:** 2026-12-03 – 2026-12-03 – pdf_classify.py: 100% on set A text and fake scans; D-020 (repaired PDFs = corrupt).

- [x] **M1-T06 · Legacy font detection (VNI / TCVN3)**
  - **Files:** `src/docsearch/text/languages/vi/legacy_fonts.py` (detection only – Vietnamese-specific, so it lives in the `vi` language pack folder), `tests/unit/text/test_legacy_detect.py`
  - **Depends on:** M0-T02
  - **Do:** heuristic score on extracted text (characteristic byte patterns like `ñ`, `ö`, `ï` in Vietnamese context) + PDF font names (`VNI-*`, `.Vn*`). Conversion comes in M4-T04.
  - **Done when:** detects known VNI and TCVN3 samples; no false positives on set A.
  - **Result:** 2026-12-03 – 2026-12-03 – vi/legacy_fonts.py detection (font names + marker density); no false positives on set A/vi/en/fr. Caveat: recall on real files unverified until survey.

- [x] **M1-T07 · Survey service**
  - **Files:** `src/docsearch/services/survey.py`, `tests/integration/test_survey.py`
  - **Depends on:** M1-T03, M1-T04, M1-T05, M1-T06
  - **Do:** stream over roots and aggregate: files by type, total pages, text/scanned/mixed pages, encrypted, corrupt, legacy-font suspects, largest files, deepest path; OCR time estimate (`sec_per_page × scanned_pages / workers`, constant refined in M3-T05). Bounded memory; progress callback.
  - **Done when:** correct counts on a generated tree with known composition.
  - **Result:** 2026-12-03 – 2026-12-03 – SurveyService/SurveyReport (services/survey.py, survey_tally.py) and failures.py; exact counts on a generated tree; 1 fix round (file split).

- [x] **M1-T08 · `survey` command**
  - **Files:** `src/docsearch/cli/commands/survey_cmd.py`
  - **Depends on:** M1-T02, M1-T07
  - **Do:** progress bar, summary table, `--out report.md|.json`. Report never includes document text.
  - **Done when:** CLI test; sample output pasted in dev-guide.
  - **Result:** 2026-12-03 – docsearch survey command (cli/commands/survey_cmd.py, services/survey_report.py): summary table, --out md/json, --aggregate-only; 0 fix rounds.

- [x] **M1-T09 · Survey robustness tests**
  - **Files:** `tests/robustness/test_survey_edge.py`
  - **Depends on:** M1-T07
  - **Do:** encrypted, corrupt, 0-byte, locked, huge page count files do not crash the survey and are counted under the right reason.
  - **Done when:** all edge cases counted, none silently dropped.
  - **Result:** 2026-12-03 – Robustness tests for encrypted/corrupt/empty/locked/denied/huge files and a no-file-dropped invariant; fixed lock reads reported as permission_denied; 0 fix rounds.

- [x] **M1-T10 · Gate: survey on the real folder**
  - **Depends on:** M1-T08, owner runs survey
  - **Do:** keep the full report in `reports/real/` (git-ignored); write [../survey-results.md](../survey-results.md) with **aggregate numbers only** (counts, percentages, page totals, time estimates – no paths, file or folder names; public repo, D-008); record priorities as decisions (e.g. is VNI conversion needed, expected OCR hours, whether .doc volume justifies Word COM). Adjust M3/M4 tasks if needed. Skill `docsearch-milestone-gate`.
  - **Done when:** survey-results.md exists; decisions logged; plan updated.
  - **Result:** 2026-12-03 – closed on synthetic data; real-folder survey still owed by the owner, requirement defaults kept (D-021); survey-results.md is a template.

## Gate result (2026-12-03)
| Criterion | Result |
| --- | --- |
| All tasks M1-T01..T09 done | pass |
| `scripts/check.ps1` + `-m "slow or windows"` | pass |
| No file silently dropped (invariant test) | pass |
| Survey run on the real folder | **not run** – owner action pending; provisional per D-021 |

Retrospective: briefs, review, STATE edits and commits all went through scripts without manual repetition. Real-data steps need the owner, so the survey results file is a template to fill once. Skills match the code.
