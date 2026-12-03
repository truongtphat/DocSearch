# M0 – Foundation and test harness

**Goal:** a clean, enforced project skeleton plus an accuracy harness that can measure everything later milestones build.
**Gate:** the harness runs end to end on generated files and produces a report.
**Status:** Done (2026-12-03)

> Project bootstrap is part of M0 (not M1) because the harness needs a package to live in – see D-001.
> Detailed Haiku briefs: [briefs/M0/](briefs/M0/) – the brief is the contract; this file is the summary.

## Tasks

- [x] **M0-T01 · Repository bootstrap and tooling**
  - **Files:** `pyproject.toml`, `.gitignore`, `.editorconfig`, `scripts/check.ps1`, `scripts/check.sh`, `docs/dev-guide.md`
  - **Depends on:** –
  - **Do:**
    - Use the existing GitHub clone (never `git init`; keep its LICENSE and .gitignore); Python 3.12 venv + pip; `src/` layout; optional dependency groups `dev`, `gui`, `build`.
    - Runtime deps: `pymupdf`, `typer`, `rapidfuzz`. Dev: `pytest`, `pytest-cov`, `hypothesis`, `ruff`, `mypy`, `import-linter`, `psutil`, `pillow`, `numpy`, `pymupdf-fonts`. Exact versions in `requirements-dev.lock`.
    - Ruff (lint + format, rules E,F,I,B,UP,SIM,RUF,PL subset), mypy `strict = true`, pytest markers: `slow`, `ocr`, `gui`, `windows`, `real_data`.
    - `scripts/check.ps1`: ruff check, ruff format --check, mypy, lint-imports, pytest (fast set). Non-zero exit on any failure.
  - **Done when:** `scripts/check.ps1` runs green on an empty package; dev-guide explains setup and commands.
  - **Result:** 2026-12-03 – Repo bootstrap: Python 3.12 venv, `pyproject.toml` (ruff, strict mypy, pytest markers, import-linter), `scripts/check.ps1`/`check.sh`, package skeleton, smoke test, dev-guide setup/commands. Deviations: import-linter runs via `lint-imports.exe`; pymupdf 2.x pulls extra transitive deps (see changelog note).

- [x] **M0-T02 · Layered package skeleton and import contracts**
  - **Files:** `src/docsearch/**/__init__.py`, `pyproject.toml` (`[tool.importlinter]`)
  - **Depends on:** M0-T01
  - **Do:**
    - Create every package from architecture §2 with a module docstring stating its responsibility.
    - import-linter `layers` contract (cli|gui → services → infrastructure → core) and `forbidden` contracts (e.g. no `fitz` outside `extractors`/`ocr`, no `sqlite3` outside `index`, no `win32*` outside `platform`).
  - **Done when:** `lint-imports` passes; a deliberate bad import in a scratch test fails it (documented in dev-guide).
  - **Result:** 2026-12-03 – 2026-12-03 – 15 layer packages + testkit with docstrings; import-linter layers + 4 forbidden contracts; test_architecture.py (17 tests); dev-guide Architecture checks. check.ps1 green, 0 fix rounds.

- [x] **M0-T03 · Common utilities**
  - **Files:** `src/docsearch/common/{errors,logging,paths,fs,hashing,timing}.py`, `tests/unit/common/`
  - **Depends on:** M0-T02
  - **Do:**
    - `errors.py`: `DocSearchError` base + `ExtractionError`, `EncryptedFileError`, `CorruptFileError`, `FileLockedError`, `RootOfflineError`, `ConfigError`.
    - `paths.py`: app data dir (`%LOCALAPPDATA%\DocSearch`), overridable for tests.
    - `fs.py`: `open_readonly()`, long-path helper (`\\?\`), `is_temp_office_file()` (`~$*`).
    - `hashing.py`: streaming BLAKE2b (1 MiB chunks).
    - `logging.py`: rotating file handler + filter that drops any record flagged as containing document text.
  - **Done when:** unit tests cover each helper, including a > 260-char path and a 0-byte file hash.
  - **Result:** 2026-12-03 – 2026-12-03 – common errors/paths/fs/hashing/timing/logging; 28 tests, 100% coverage; check.ps1 green, 0 fix rounds.

- [x] **M0-T04 · Domain models and enums**
  - **Files:** `src/docsearch/domain/{models,enums}.py`, `tests/unit/domain/`
  - **Depends on:** M0-T02
  - **Do:** frozen dataclasses and enums listed in architecture §2 (`FileKind`, `TextSource`, `FileState`, `JobState`, `FailureReason`, `OcrMode`, `ExtractedPage`, `FileRecord`, `SearchHit`, `RunSummary`). `FailureReason` codes are stable strings (used by GUI translations).
  - **Done when:** models are immutable, typed, and documented; tests check enum codes never change accidentally (snapshot).
  - **Result:** 2026-12-03 – 2026-12-03 – 8 enums with snapshot-tested codes; 4 frozen slotted models with validation; 21 tests; check.ps1 green, 0 fix rounds.

- [x] **M0-T05 · Offline guarantee and library confinement checks**
  - **Files:** `tests/test_bans.py`, `tests/conftest.py`
  - **Depends on:** M0-T02
  - **Do:**
    - Static test: walk `src/` AST, fail on imports of `socket`, `ssl`, `requests`, `urllib`, `http`, `httpx`, `aiohttp`, `ftplib`, `smtplib`, `websocket*`, `asyncio`.
    - Confinement: `fitz` only in extractors/ocr, `sqlite3` only in index, `win32*` only in platform, `PySide6` only in gui, `typer` only in cli.
    - Runtime guard: autouse fixture that monkeypatches `socket.socket` to raise, so any library opening a connection fails the test.
  - **Done when:** both checks run in `check.ps1`; a planted `import urllib.request` makes the build fail.
  - **Result:** 2026-12-03 – 2026-12-03 – static network/confinement bans + autouse runtime socket guard; planted violation fails; 56 ban tests; check.ps1 green, 0 fix rounds.

- [x] **M0-T06 · Test set A generator – text PDFs with known text**
  - **Files:** `src/docsearch_testkit/{truth,corpus,pdf_gen,__main__}.py`, `tests/unit/testkit/` (font: Noto Sans from the `pymupdf-fonts` package, no font files committed)
  - **Depends on:** M0-T03
  - **Do:**
    - Vietnamese + English sample corpus: contracts, invoices, amounts, dates, tax codes, names, tables, headers/footers, hyphenated line breaks.
    - Generate multi-page PDFs with PyMuPDF; write ground truth JSON (`file, page, text`) next to each.
    - Deterministic (seeded) so reruns produce identical files.
  - **Done when:** generator produces ≥ 50 PDFs; extracting them back with PyMuPDF matches ground truth exactly (NFC).
  - **Result:** 2026-12-03 – 2026-12-03 – testkit set A generator: 60 PDFs/233 pages, deterministic, truth==extraction, fake MSTs fail checksum; 8 tests; check.ps1 green, 0 fix rounds.

- [x] **M0-T07 · Fake-scan generator (degradation profiles)**
  - **Files:** `src/docsearch_testkit/scan_effects.py`, `src/docsearch_testkit/profiles.toml`
  - **Depends on:** M0-T06
  - **Do:** render set A pages to images at 200/300 DPI and apply composable effects: tilt, blur, noise, grey background, faded ink, JPEG artifacts. Named profiles (`clean_300`, `office_scan`, `poor_fax`, `phone_photo`). Output image-only PDFs + same ground truth.
  - **Done when:** each profile generates output; produced PDFs have no text layer (verified).
  - **Result:** 2026-12-03 – 2026-12-03 – 4 scan profiles from 6 seeded effects; scanned PDFs have no text layer; truth copied; 32 tests; check.ps1 green, 0 fix rounds. Deviation: JPEG q95 page images.

- [x] **M0-T08 · Golden query format and loader**
  - **Files:** `src/docsearch/accuracy/golden.py`, `src/docsearch_testkit/golden_gen.py`, `tests/fixtures/golden/{schema.md,example.toml}` (the generated list is produced next to set A, not committed)
  - **Depends on:** M0-T04, M0-T06
  - **Do:** TOML format: `id, query, options (exact/fuzzy/type/folder), expect = [{file, page}], must_not = [...], tags, author`. Validating loader with clear error messages (line, field).
  - **Done when:** loader rejects malformed entries with useful errors; a generated golden list for set A exists covering the categories in requirements ("Golden query list").
  - **Result:** 2026-12-03 – 2026-12-03 – golden TOML format + validating loader + generator (93 queries, 17 categories, independent oracle); 27 tests; check.ps1 green, 0 fix rounds. Decisions: D-017.

- [x] **M0-T09 · Accuracy metrics**
  - **Files:** `src/docsearch/accuracy/metrics.py`, `tests/unit/accuracy/test_metrics.py`
  - **Depends on:** M0-T08
  - **Do:** CER (Levenshtein on NFC, accents count as errors; also an accent-insensitive CER for diagnosis), recall, precision, page accuracy, completeness (every file indexed or in failures).
  - **Done when:** tests with hand-computed expected values pass, including Vietnamese accent-only differences.
  - **Result:** 2026-12-03 – 2026-12-03 – CER, recall/precision/page accuracy, must_not, tag aggregation, completeness; 27 tests, 100% coverage; check.ps1 green, 0 fix rounds. Decisions: D-018.

- [x] **M0-T10 · Harness runner and report**
  - **Files:** `src/docsearch/accuracy/{runner,report}.py`, `tests/accuracy/test_harness_e2e.py`
  - **Depends on:** M0-T08, M0-T09
  - **Do:** runner takes a `search(query, options) -> list[SearchHit]` callable and a text provider, so it works before the real engine exists. Writes `reports/accuracy-<date>.md` and `.json` with per-category tables and a pass/fail against targets.
  - **Done when:** runner works with a fake search function in tests.
  - **Result:** 2026-12-03 – 2026-12-03 – runner + verdicts + Markdown/JSON report, engine errors non-fatal, no document text in reports; 8 tests; check.ps1 green, 0 fix rounds (one orchestrator privacy fix).

- [x] **M0-T12 · Public repo hygiene check and pre-commit hook**
  - **Files:** `tests/test_repo_hygiene.py`, `.githooks/pre-commit`, `scripts/install-hooks.ps1`, `tests/fixtures/hygiene_allowlist.txt`
  - **Depends on:** M0-T01
  - **Do:** scan all files git would publish for office documents, large files, emails, personal Windows paths, secrets, `.env` files, real (checksum-valid) tax codes and real-data folders; masked failure output; pre-commit hook. See D-008.
  - **Done when:** every rule proven against planted violations; current repo passes; hook installed; dev-guide updated.
  - **Result:** 2026-12-03 – `tests/test_repo_hygiene.py` (8 rules, masked output, planted-violation self-tests), `.githooks/pre-commit`, `scripts/install-hooks.ps1`, empty allowlist, dev-guide section. Hook file is committed but NOT yet installed (`core.hooksPath` needs owner/orchestrator approval to set).
  - _Run this right after M0-T01 (before other tasks) so every later commit is protected._

- [x] **M0-T13 · Workflow harness tools in skills**
  - **Files:** `.claude/skills/docsearch-phase/scripts/{plan_tool,state_tool}.py` + tests; `.claude/skills/docsearch-commit/scripts/commit_tool.py` + tests; `.claude/skills/docsearch-skill-authoring/scripts/skill_lint.py` + tests; SKILL.md updates for `docsearch-phase`, `docsearch-resume`, `docsearch-milestone-gate`, `docsearch-commit`
  - **Depends on:** M0-T01, M0-T12
  - **Do:** follow `docsearch-skill-authoring`; stdlib-only scripts with `--root` for tests:
    - `plan_tool.py` – `next` (next runnable task by dependencies, in-progress first, gate last, owner-waiting reported), `status` (counts per milestone), `mark <ID> --in-progress | --blocked "<why>" | --done "<result>" | --open` (edits the task line and **Result** line only), `lint` (unique IDs, required fields, unknown/cyclic dependencies, missing briefs for the current milestone).
    - `state_tool.py` – `show`, `get <key>`, `set Key=value …` (validates Stage, refreshes Updated), `history "<text>"` (keeps last 5).
    - `commit_tool.py` (skill `docsearch-commit`, exact behaviour and exit codes in its SKILL.md) – `check <ID>` (manifest vs one `git status`), `add-files <ID> <paths…>`, `task <ID>` (check → ledger entry → STATE `Last committed task` → `git add -- <exact paths>` → commit with title + attribution; aborts on unexpected files or hook failure), `push <M> [--dry-run]` (clean tree, ledger tasks all committed, fast-forward only, no forbidden outgoing files, no-reply emails, README roadmap = plan, tag free → tag + push; never force). Tests use temporary git repos with a local bare "origin".
    - `skill_lint.py` – every skill: frontmatter name = folder, description present, relative links resolve, each script has a test, unique script/test names, stdlib-only and no network imports, listed in CLAUDE.md; agents have name/description/model.
    - Update the skills to call these tools instead of manual steps.
  - **Done when:** each tool tested (success, every failure exit code, unrelated content preserved byte-for-byte); `commit_tool` tests prove it never stages unlisted files, refuses unexpected changes, never force-pushes and stops on behind/diverged remotes; `plan_tool lint` and `skill_lint` pass on the real repo; `plan_tool next` returns the expected task; M0-T13 itself is committed with `commit_tool.py task M0-T13`; skills updated; check.ps1 green.
  - **Result:** 2026-12-03 – `plan_tool`, `state_tool`, `commit_tool`, `skill_lint` (stdlib, typed, 56 tests incl. temp-repo commit/push tests with a bare origin); check.ps1 now covers `.claude/skills` and runs both lints; skills updated to use the tools. Extra safety: hook failure restores ledger/STATE; failed push removes the local tag.

- [ ] **M0-T11 · Gate: harness end to end** _(in progress)_
  - **Depends on:** M0-T01 … M0-T10, M0-T12, M0-T13
  - **Do:** run generators → baseline searcher (naive substring over ground truth) → runner → report. Use skill `docsearch-milestone-gate`.
  - **Done when:** report produced; `check.ps1` green; README milestone status updated; changelog entry.
  - **Result:** 2026-12-03 – gate passed; demo, reports in `reports/m0/`; see Gate result below.

## Gate result (2026-12-03)

Gate: the harness runs end to end on generated files and produces a report. **Passed.**

| Criterion | Measured | Result |
| --- | --- | --- |
| Tasks M0-T01 … M0-T13 done | 13 of 13 (this gate is T11) | pass |
| `check.ps1` (ruff, format, mypy strict, import-linter, pytest, plan lint, skill lint) | CHECK OK, 327 tests | pass |
| Demo `python -m docsearch_testkit demo` end to end | set A (60 PDFs / 233 pages), 93 golden queries, reports written | pass |
| Baseline searcher | 5/5 verdicts: recall 1.0, page accuracy 1.0, must-not 0, CER 0, silent skips 0 | pass |
| Deliberately lossy searcher is caught | recall 0.69, failed ids listed | pass |
| Network ban and library confinement tests | planted violation fails the build | pass |

Reports: [accuracy-baseline.md](../../reports/m0/accuracy-baseline.md), [accuracy-lossy.md](../../reports/m0/accuracy-lossy.md) (+ JSON). All data synthetic.

Notes: the baseline normalises money/date/code/line-break forms (a plain substring search missed 22 of 93 queries on purpose-built format variants) – D-019. The scan generator (240 scanned files) was verified separately; the demo does not include it.

Retrospective: (1) each task repeated the same close sequence (changelog entry, `plan_tool mark`, `state_tool set`, `add-files`, `commit_tool task`) – candidate for a `close_task` harness script in `docsearch-phase`; (2) implementers twice put notes inside the `## Files` manifest – the brief template now says to use `## Notes`; (3) `state_tool set` rejects unknown key names with no hint – add key list to its error. Skills checked: commands and formats still match.