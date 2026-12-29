# Developer guide

Keep this file current whenever tooling changes.

## Setup
Requires **Python 3.12** (64-bit) on Windows 10/11. The global `python` may be a newer version; always use the project venv.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e ".[dev]"
```

The exact versions of the dev environment are recorded in `requirements-dev.lock`
(regenerate with `.venv\Scripts\python -m pip freeze --exclude-editable > requirements-dev.lock`).

## Everyday commands
| Command | What |
| --- | --- |
| `powershell -ExecutionPolicy Bypass -File scripts/check.ps1` | Ruff lint and format check, mypy strict, import contracts, tests (fast set, plus the offscreen `gui` set). Prints `CHECK OK` on success; must pass before ticking a task |
| `bash scripts/check.sh` | Same checks from Git Bash |
| `.venv\Scripts\python -m pytest -m "not slow"` | Fast tests |
| `.venv\Scripts\python -m pytest -m slow` | Performance / large tests |
| `.venv\Scripts\python -m pytest -m real_data` | Tests on the owner's real samples (not in the repo) |
| `.venv\Scripts\python -m ruff format src tests` | Format code |
| `py -3 .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py` | Regenerate the Google Antigravity mirror (`.agents/skills`, `.agents/agents`, `AGENTS.md`) from `.claude/` and `CLAUDE.md` after editing a skill, agent or CLAUDE.md; `check` (run by `check.ps1`) fails while it is stale (D-099) |
| `.venv\Scripts\python .claude/skills/docsearch-gui-screenshot/scripts/gui_shots.py --out reports/screens` | Screenshots of every tab and dialog on a synthetic index (git-ignored `reports/screens/`); see the skill |

**Build.** `powershell -ExecutionPolicy Bypass -File scripts/build.ps1` builds the one-folder package in `dist/DocSearch/` (needs the `build` extra and a local Tesseract), prints a size report and runs the smoke checks. Output (`dist/`, `build/work/`) is git-ignored. Besides Tesseract, the build needs three inputs: SumatraPDF's 64-bit installer, 7-Zip's 64-bit console program (for `.7z` and `.rar` archives, D-073) and the Tesseract language data. Fetch them all with `scripts/fetch_build_inputs.ps1`, described in [Build inputs and CI (M10)](#build-inputs-and-ci-m10); it prints the `build.ps1` arguments to use (`-SumatraInstaller`, `-SevenZipDir`, `-TessdataDir`, and `-TesseractDir` when Tesseract was installed by the script).
The build copies SumatraPDF to `dist\prereq\` and never runs it; the setup offers it (D-072), and it stays out of `dist\DocSearch\`.

The build checks that `7z.exe` is 64-bit, bundles the two 7-Zip programs under `tools\7zip\` and ships the
licence as `licenses\7-Zip-License.txt`. Tests marked `sevenzip` use the same program and skip without it.

`check.ps1` stops at the first failing step and prints `CHECK FAILED at: <step>`.

Faster, same steps: `.venv\Scripts\python .claude/skills/docsearch-phase/scripts/parallel_check.py` reads the steps from `check.ps1` and runs the tests in parallel chunks of about equal run time, longest first (the time of each test file is kept in `.cache/parallel_check.json`, git-ignored; delete it to start over), then the files with real OCR workers alone (`--workers`, default 5; `--dry-run` lists them; `--only "pytest 17/28"` runs one part again after a time limit failed on a busy PC). GUI and other tests never share a process.

## Build inputs and CI (M10)

Every input of the installer build is listed in `build/build-inputs.json` (D-075) with its official URL, version and SHA-256: SumatraPDF, 7-Zip, Tesseract, Inno Setup and the `eng`, `vie` and `osd` language data from the `tessdata_fast` repository of `tesseract-ocr`. Only official sources are allowed.

**Local fetch.** From the project root, into an empty folder outside the repo:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/fetch_build_inputs.ps1 -Dest "$env:LOCALAPPDATA\DocSearchDev\inputs"
```

Each file is downloaded to `<Dest>\downloads`, its SHA-256 is checked, and only then is it copied or extracted under `<Dest>`. A file with a different hash is deleted and the script stops with `FETCH FAILED at: <input>`. Without `-Install` the script downloads and checks everything but installs nothing: install Tesseract once with `winget install --id UB-Mannheim.TesseractOCR` (see [OCR setup (M3)](#ocr-setup-m3)) and Inno Setup once with `winget install --id JRSoftware.InnoSetup` (a per-user install is found by `scripts/installer.ps1`). With `-Install` the script also runs the Tesseract and Inno Setup installers; that mode is meant for CI runners. The script ends with `FETCH OK` and prints the `build.ps1` arguments.

**Updating an input.** Change `url`, `version` and `sha256` in `build/build-inputs.json` together. Take the new hash with `Get-FileHash -Algorithm SHA256 <file>` on a file downloaded from the official source. Then run `.venv\Scripts\python -m pytest -q tests/test_build_inputs.py`: it checks the manifest and that the pinned SumatraPDF and 7-Zip versions match the third-party notices, so update the notices in the same change when a version changes.

**Python packages.** The workflow installs `requirements-dev.lock`. Regenerate it after changing dependencies, as described in [Setup](#setup).

**CI.** `.github/workflows/installer.yml` (workflow "Installer build") runs when a milestone tag `M*-done` is pushed (`commit_tool.py push` does this) and on request: on GitHub open **Actions → Installer build → Run workflow**. It fetches the inputs with the same script, runs `build.ps1` and `installer.ps1` on a Windows runner and uploads the workflow artifact `DocSearch-Setup-<ref>` (for example `DocSearch-Setup-M10-done`). The artifact holds `DocSearch-Setup.exe` and `installer.sha256.txt` and is kept for 90 days. **Draft releases (D-076).** A milestone tag, or a manual run with **Make a draft release** ticked (off by default), also creates a **draft** release with both files attached: a tag run is named after the tag, a manual run `v<version>-build.<run number>` (version from `pyproject.toml`). A draft is visible only to people with write access; check the installer, then press **Publish** on the release page to make it public (GitHub then creates the tag on the built commit). Only the small `release` job has write access; it runs on Linux, downloads the build artifact and calls `gh release create`, and never checks out or runs project code. The build job's token stays read-only.

## Public repo safety
The repo is public on GitHub; everything committed is visible forever. CLAUDE.md "Public repository" has the full rules. In short:
- No real documents, real file or folder names, real queries or OCR corrections, and no screenshots of real documents. Test data is synthetic. Tax codes in test data must fail the official checksum.
- No personal data: no emails (except placeholders and `noreply` addresses), no user-profile paths such as `C:\Users\<name>` (placeholders are fine), no staff names.
- No secrets: no tokens, keys, passwords or `.env` files.

**Real data lives outside the repo.** Owner samples are read from `DOCSEARCH_REAL_DATA` (a folder outside the repo). Reports from real data go to `reports/real/`, which is git-ignored. Tests that need real data use the `real_data` marker and skip when the variable is not set.

**The check.** `tests/test_repo_hygiene.py` scans every file git would publish (tracked, plus untracked files that are not ignored) and fails on: office or binary documents, files of 1 MB or more, email addresses, Windows user-profile paths, secrets, `.env`/key files, valid Vietnamese tax codes after `MST`, and real-data folders. Failure output shows the path, line and rule with the matched text masked. The check runs as part of `scripts/check.ps1`. Exceptions go in `tests/fixtures/hygiene_allowlist.txt` and need an entry in `docs/decisions.md`.

```powershell
.venv\Scripts\python -m pytest tests/test_repo_hygiene.py -q
powershell -ExecutionPolicy Bypass -File scripts/install-hooks.ps1   # once per clone
```

`install-hooks.ps1` sets `core.hooksPath` to `.githooks`. The pre-commit hook then runs the hygiene test before every commit.

**Commit email.** Set a GitHub no-reply address so your real email is not published in commits (placeholders only; use your own GitHub ID and login):
```powershell
git config user.email "<id>+<username>@users.noreply.github.com"
```

## Architecture checks
`import-linter` (run by `check.ps1` as the `imports` step, or directly with `.venv\Scripts\lint-imports`) enforces the layer rules from [architecture.md](architecture.md) §1. The contracts live in `[tool.importlinter]` in `pyproject.toml`:
- **Layered architecture** – `cli` and `gui` sit above `services`; `services` sits above the infrastructure packages; infrastructure sits above `text`/`config`, then `domain`, then `common`. Siblings separated by `|` may not import each other; siblings separated by `:` may, but the forbidden contracts below still apply.
- **Forbidden contracts** – `extractors`, `ocr`, `index`, and `accuracy` may not import the infrastructure packages they must stay independent of.

Reading a failure: `lint-imports` prints `Contracts: N kept, M broken`. Under **Broken contracts** it names the contract, then each offending import as `source -> target (l.<line>)`. Fix the import (move the shared helper down a layer, or pass the dependency in through the constructor); do not edit the contract to make it pass.

Bans on external libraries are not import-linter contracts. They live in `tests/test_bans.py` (M0-T05), which runs as part of the pytest step. It has two parts:

- **Static ban (AST, never imports the file).** Every `.py` file under `src/docsearch`, `src/docsearch_testkit` and `.claude/skills/*/scripts` is parsed. Top-level names from `import` and `from ... import` are collected, plus string literals passed to `importlib.import_module(...)` or `__import__(...)`. Relative imports are ignored. Skill scripts get only the network ban.
  - **Network modules are never allowed** (`socket`, `ssl`, `http`, `urllib`, `requests`, `httpx`, `asyncio`, and the others in `NETWORK_MODULES`). The failure names the module and the file. There is no exception list. The only future exemption is the separate `docsearch_cloud` package (architecture.md §9), which the scan does not cover.
  - **Confined libraries** (`CONFINED` in `tests/test_bans.py`) may be imported only from the packages that own them: `fitz`/`pymupdf` from `extractors` and `ocr`, `sqlite3` from `index`, `win32*`/`pythoncom`/`pywintypes` from `platform`, `PySide6` from `gui`, `typer` from `cli`. Checked for `docsearch.*` only; `docsearch_testkit` is dev-only and may use `fitz`.
- **Runtime guard.** `tests/conftest.py` has an autouse fixture that patches `socket.socket.connect`, `connect_ex`, `socket.create_connection` and `socket.getaddrinfo` for every test. Any non-loopback host raises `NetworkBlockedError` (`tests/_guards.py`). Loopback (`127.0.0.1`, `::1`, `localhost`) stays allowed for `socketpair` and `multiprocessing`.

**Allowing a library in a new package:** add it to `CONFINED` with the package prefixes that may import it, and record the decision in [decisions.md](decisions.md) in the same change. Do not add a network module to any list. Do not edit the test to skip the check.

**Proving the check fails:** add `import urllib.request` to a module under `src/docsearch`, run `.venv\Scripts\python -m pytest tests/test_bans.py -q`, and confirm it fails with the module name in the message. Remove the line and rerun.

## Survey

`docsearch survey [ROOT ...] [--out FILE] [--aggregate-only]` counts files, pages and problems
under the source folders. Without arguments it uses the `roots` set in the config.

- Progress is one status line on stderr, shown only in a terminal. `docsearch --json survey`
  prints the report as JSON on stdout and nothing else.
- `--out FILE` writes the report: `.md` for Markdown, `.json` for JSON. Any other extension is
  a usage error (exit 2). Parent folders are created.
- `--aggregate-only` removes every file path from the report and from the warnings, leaving
  numbers only. Use it for any report that may be copied into the repository.
- Keep real reports in `reports/real/` (git-ignored), for example
  `docsearch survey --out reports/real/survey.md`. Committed docs may hold aggregate numbers only.
- Exit codes: 0 when the survey ran (also when some roots were offline), 2 usage, 3 config,
  4 when every root was offline.

Sample table from a generated set (`.venv\Scripts\python -m docsearch_testkit a --out <folder>
--count 6`; synthetic data, no real files):

```
Measure               Value
--------------------  ---------
Files seen            6
Files readable        6
Files with problems   0
Total size (bytes)    1,625,479
PDF pages             16
Text pages            16
Scanned pages         0
Mixed pages           0
Scanned share         0.0%
Legacy font files     0
OCR estimate (hours)  0.0
No problems found.
```

## Index, search and open

- `docsearch index [ROOT ...]` brings the index in line with the folders (new, changed, touched,
  deleted, moved and failed files). Without arguments it uses the `roots` in the config. Exit 2
  when no root is given, 3 for a bad config.
- `docsearch extract-archives [ROOT ...] [--dry-run] [--yes]` shows which ZIP, 7z and RAR archives
  would be extracted into new folders next to them, asks for confirmation, then extracts and prints
  a summary by reason (D-073). `--dry-run` only lists the targets; `--json` needs `--yes` or `--dry-run`.
- `docsearch search "words" [--folder DIR] [--type pdf|docx|doc] [--exact] [--page N]
  [--group|--no-group]` prints numbered results with a highlighted snippet. By default
  (`--group`) there is one entry per file, with its matching pages listed; `--no-group` prints one
  entry per page. `docsearch open N` opens file N at its best page in grouped mode. Words match
  without accents unless `--exact`.
  `--fuzzy` also finds words with OCR typos: a word of four or more letters matches a page word
  one letter off (two letters off for eight or more letters); exact hits are listed first.
  Words under four letters and phrases match exactly. `--json` prints the hits as data.
  `--match all|any|phrase|prefix|contains` chooses how words combine (prefix: each word at least
  2 letters; contains: at least 3 characters, accents ignored, not with `--exact`; `--fuzzy` only
  with `all`). `--sort relevance|newest|oldest` orders by the file's modified date when not
  relevance. `--limit N` sets results per page (1-100). `--no-snippets` prints no document text
  (plain and JSON: `snippet` is null). `date:` also takes `YYYY-MM`, `YYYY-Qn` and quick periods
  (`today`, `last-7-days`, `this-month`, `last-month`, `this-quarter`, `last-quarter`,
  `this-year`, `last-year`). With no words but a filter (`docsearch search --type pdf
  "date:last-month"`) the command lists the matching files, newest first, and `open N` opens
  file N at page 1. A line `Options: …` names the match type, sort and dates in use when any is
  not the default (M11, D-080).
  `search` exits 0 when it finds something, 5 when it finds nothing, 2 for a bad query or option
  (D-083). The `--json` fields of `search` and `status` are documented in
  [cli-json.md](cli-json.md); a test checks the output against that page. The read-only agent
  command for AI agents lives in `integrations/agents/` (`claude-code/docsearch.md` and
  `AGENTS.md`); `tests/test_agent_command.py` checks that it names only flags, values and `date:`
  forms that the CLI has (M11, D-081).
- `docsearch open N [--folder]` opens hit N of the last search: a PDF opens at its page in
  SumatraPDF when it is on PATH, in the per-user folder (%LOCALAPPDATA%) or in Program Files, otherwise in the default viewer. `--folder`
  selects the file in Explorer. A moved or deleted file exits with 1 and asks for `docsearch index`.
- The last search is kept in `last_results.json` in the app data folder: paths and page numbers
  only, never snippet text.

## Status and OCR control

- `docsearch status [--json]` shows the files by state, the OCR pages done and total (running,
  failed, paused), the OCR rate (pages completed in the last 5 minutes, divided by 5) and the ETA
  (pages left divided by that rate; `unknown` when nothing finished in the window), the last
  indexing run and the failed paths counted by reason, plus a Type / Files table (indexed, non-failed
  files per kind; `unknown` only when non-zero) and `Pages stored` (same number as the search corpus
  count). `--json` carries `files_by_kind` and `pages`. No paths are printed.
  With no index yet it prints `no index yet: ...` on stderr and exits 0; `--json` prints the
  empty report instead.
- `docsearch pause` stops the OCR workers from taking new pages (pages already running finish);
  `docsearch resume` lets them continue. Both print `OCR state: paused` or `OCR state: run`
  (`--json`: `{"ocr_state": ...}`) and can be repeated safely. They only change the stored state.
  A pause survives `docsearch index`: while OCR is paused the index run does not start the
  workers, the pages stay queued, and the run prints `OCR is paused - run docsearch resume`
  on stderr. The next `docsearch index` after `resume` OCRs them.
- `docsearch retry PATH` re-queues one failed file and `docsearch retry --all` every failed file,
  through the same `StatusService.retry` / `retry_all` calls as the Problems tab. Both print
  `Queued N file(s) ...` (`--json`: `{"queued": N}`). PATH must be in the problem list (matched
  case-insensitively), else exit 2. Give exactly one of PATH or `--all`.
- `docsearch logs` prints the newest entries of a day's log (default today; `--day YYYY-MM-DD`, `--level all|warning|error`, `--lines N` default 200, `--contains TEXT`). `--follow` keeps printing new lines until Ctrl+C (exit 0); `--folder` prints the log folder only. Same reader as the Log tab (`LogService`, D-101). No match: exit 5 with a plain message on stderr. `--json` schema: [cli-json.md](cli-json.md#logs). Example: `docsearch logs --level error --lines 50`.

Sample from a generated set (synthetic names; paths shortened; per-page view, `--no-group`):

```
> docsearch search "bang chu cai" --no-group --page 1
Found 16 results in 0.00 s  (searched 6 files, 16 pages)

 1. D:\Demo\2021\Hoa don\Hoa don 01.pdf   page 3
    ...Công ty TNHH MTV Trúc Xanh Mẫu Bảng chữ cái: à á ả ã ạ ă ằ ắ ẳ ẵ ặ â ầ ấ ẩ ẫ ậ è é...

 2. D:\Demo\2022\Hop dong\Memo_mixed_004.pdf   page 1
    ...Công ty Cổ phần Đại Bàng Thử Bảng chữ cái: à á ả ã ạ ă ằ ắ ẳ ẵ ặ â ầ ấ ẩ ẫ ậ è é...

Showing 1–10 of 16.  Open: docsearch open 1   More: --page 2
```

## E-invoices (M13)

Commands of `docsearch invoices` (M13-T09). Each one is a thin layer over the invoice service: the
filters, sorts and totals are the same as in the Invoices tab. `--json` (a global option, put before
`invoices`) prints the schema of [cli-json.md](cli-json.md#invoices); amounts are strings there.

- `docsearch invoices list [--seller TEXT] [--buyer TEXT] [--tax-code TEXT] [--min AMOUNT] [--max AMOUNT] [--period PERIOD] [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--flagged] [--currency CODE] [--source xml|pdf|scan]... [--needs-checking] [--sort date-desc|date-asc|total-desc|total-asc|seller] [--limit N] [--offset N]` prints a table, the rows shown and the totals per currency; amounts still to check are marked `?` and not added. Example: `docsearch invoices list --period this-quarter --flagged`.
- `docsearch invoices show REF_OR_PATH` shows one XML invoice (`12`): parties, items, rates, totals, flags with their values and the linked PDF; or one invoice read from a PDF or scan (`r12`): its fields, failed checks and copies. Example: `docsearch invoices show r12`.
- `docsearch invoices export FILE.xlsx [--overwrite]` writes the matching invoices to an Excel file with the Invoices, Lines and Flags sheets, and Fields when there are invoices read from PDFs; it takes the same filters. Example: `docsearch invoices export invoices.xlsx --min 1000000 --currency VND`.

Exit codes: 0 ok, 1 failure (for example the Excel file cannot be written), 2 bad option or value
(a non-plain amount such as `1e3`, a date that is not real, an unknown invoice, or an existing
export file without `--overwrite`), 5 `list` found no invoice (the output is still printed).

## AI agent access (MCP)

Commands of `docsearch mcp` (M12-T04, D-088). Each one is a thin layer over the access service;
`--json` (a global option, put before `mcp`) prints JSON on stdout and the warnings on stderr.

- `docsearch mcp serve` runs the MCP server on stdin and stdout; an agent app starts it, not you.
  Example: `docsearch --config D:\Tools\agents.toml mcp serve` (the config file is read instead of the default).
- `docsearch mcp enable [--accept-warning]` shows the cloud warning and turns agent access on after you type `yes`. Example: `docsearch mcp enable --accept-warning`.
- `docsearch mcp disable` turns agent access off and keeps the approvals. Example: `docsearch mcp disable`.
- `docsearch mcp clients [--json]` lists the agent apps that connected and their state. Example: `docsearch --json mcp clients`.
- `docsearch mcp approve NAME [--allow-text] [--accept-warning]` approves an agent app; `--allow-text` also lets it read document text after a second `yes`. Example: `docsearch mcp approve "Example Agent"`.
- `docsearch mcp revoke NAME` revokes an agent app and clears its text access. Example: `docsearch mcp revoke "Example Agent"`.
- `docsearch mcp config [--client desktop|code|generic|all]` prints the setup snippets for Claude Desktop, Claude Code and other MCP clients, using the running program. Example: `docsearch mcp config --client code`.

Exit codes: 0 ok, 1 refused or unknown agent app, 2 usage error, 3 broken config file.

The tools, access levels, JSON keys, errors and the audit line are documented in [agent-tools.md](agent-tools.md); the user-facing setup is in [integrations/agents/mcp/README.md](../integrations/agents/mcp/README.md). `tests/test_agent_docs.py` checks that every tool, access level and `mcp` command appears in those pages and in the user guides. The packaged build runs the MCP smoke check `build/smoke_mcp.py` against `docsearch-cli.exe mcp serve` (step "smoke: mcp serve answers initialize" in `scripts/build.ps1`): it writes one `initialize` line to a temp data folder and expects one JSON-RPC reply named `DocSearch`. To run it by hand: `python build\smoke_mcp.py --python-module .venv\Scripts\python.exe <empty folder>`.

## Accuracy harness
The harness measures search and extraction against ground truth. Its code is `src/docsearch/accuracy` (scoring, runner, reports) and `src/docsearch_testkit` (test-data generators and the baseline searchers). Generated data goes to `tests/.generated/` (git-ignored).

**Generate the test data** (set A is text PDFs with exact truth sidecars `*.truth.json`; the golden list is built from those sidecars, never from extraction):
```powershell
.venv\Scripts\python -m docsearch_testkit a --out tests\.generated\set_a --count 60
.venv\Scripts\python -m docsearch_testkit scans --set-a tests\.generated\set_a --out tests\.generated\scans
.venv\Scripts\python -m docsearch_testkit golden --set-a tests\.generated\set_a --out tests\.generated\golden.toml
```
The golden list is TOML (`docsearch.accuracy.golden`). Each query has the expected `(file, page)` locations and optional `must_not` locations. The generator's oracle (`golden_gen.fold`) is written separately from `docsearch.text`, so the engine is not tested against its own normalisation.

**Run the demo** (M0-T11, end to end: set A, golden list, a baseline searcher and a deliberately lossy copy of it):
```powershell
.venv\Scripts\python -m docsearch_testkit demo --work tests\.generated\demo --out reports\m0
```
It prints one line per run, for example `baseline: 5/5 verdicts passed` and `lossy: recall 0.69 – FAILED (expected)`. The exit code is 0 only when the baseline passes every verdict and the lossy run fails. An existing set A or golden list in `--work` is reused; delete the folder to regenerate it.

**Reports** go to the `--out` folder: `accuracy-<run>.md` (verdicts first, then search, text and completeness sections, failed queries listed by id and query) and `accuracy-<run>.json` (same numbers, sorted keys). Reports hold numbers, file paths and query strings, never page text. Reports from real data go to `reports/real/` (git-ignored). `reports/m0/` holds the gate reports, which are committed only at the milestone gate.

**Generate set C (edge cases, M3-T12)**: one folder per edge case (encrypted, truncated, zero-byte, 1,000 tiny pages, rotated pages, text and scan in one file, Vietnamese NFC and NFD names, a path over 260 characters, duplicates, fake `.pdf` files, a locked file on Windows, a blank scan). Each file is synthetic and has an expected outcome: indexed, or failed with a reason code. The robustness test `tests/robustness/test_set_c.py` indexes the set and checks every file (completeness 100%, zero silent skips). Scans in set C are pictures rendered from text, so real OCR can read them.
```powershell
.venv\Scripts\python -m docsearch_testkit c --out tests\.generated\set_c
```
`--big-pages` sets the page count of the tiny-pages file (default 1000; the fast test uses 60), `--seed` the random seed. A new edge case is one builder in `src/docsearch_testkit/edge_cases.py` added to `BUILDERS`; the robustness test picks it up automatically.

**Targets** are the defaults of `docsearch.accuracy.runner.Targets` (requirements/DocSearch.md, "Targets"). Do not change them to make a run pass; fix the cause instead.

**E-invoice accuracy and speed (M13-T13).** Code: `src/docsearch/accuracy/einvoice_*.py`; the synthetic set comes from `docsearch_testkit.einvoice_gen`.
- Synthetic (fast, in the default run): `.venv\Scripts\python -m pytest -q tests/accuracy/test_einvoice_fields.py`. Every field is compared with the sidecar truth (precision and recall must be 1.0), every broken invoice must raise exactly its rule, and every file must end with its expected outcome. `write_einvoice_report(path, fields, flags)` writes `path` (Markdown) and `path.json`; it holds numbers only.
- Real data (never committed): set `DOCSEARCH_REAL_DATA` to the folder that has an `einvoice` subfolder, then `.venv\Scripts\python -m pytest -q -m real_data tests/accuracy/test_einvoice_fields.py`. It writes `reports/real/einvoice_survey.md` (counts by outcome, reason code and rule only) and `reports/real/einvoice_spotcheck.md` (20 random invoices with file names and values, for the owner to check against the PDFs). Both are git-ignored; do not copy values from them into committed files.
- Speed (slow): `.venv\Scripts\python -m pytest -q -s -m slow tests/performance/test_invoice_speed.py` prints the indexing time of 5,000 generated e-invoices (budget 10 minutes) and the p95 of 30 invoice list queries on 50,000 invoices (budget 0.2 s).

**Field accuracy (M15-T03).** Code: `src/docsearch/accuracy/field_*.py`. `evaluate` scores expected documents against read records (precision and recall per field, sure fields, document types; groups never merged) and `write_field_report` writes the Markdown and JSON reports. Synthetic tests: `.venv\Scripts\python -m pytest -q tests/accuracy/test_field_eval.py tests/accuracy/test_field_report.py tests/accuracy/test_field_sheet.py`. The owner checks real documents in an `.xlsx` sheet written by `write_sheet`; the filled sheet is `$DOCSEARCH_REAL_DATA\fields.xlsx` and is read by `read_sheet`. Sheets and real reports are never committed (`reports/real/` is git-ignored).

**Contract speed and field accuracy (M15-T16).**
- Speed (slow, generated data): `.venv\Scripts\python -m pytest -q -s -m slow tests/performance/test_contract_speed.py` prints the p95 of 60 page-and-count queries on 50,000 contracts (budget 0.2 s, asserted), the time of the totals (no budget), and the mean milliseconds per file of the field pass over 500 files with its peak memory (budget 1.5 GiB). Run it with nothing else running: the numbers move with the load on the PC.
- Real data (never committed): with `DOCSEARCH_REAL_DATA` set, `.venv\Scripts\python -m pytest -q -s -m real_data tests/accuracy/test_real_contracts.py` reads the checked rows of `$DOCSEARCH_REAL_DATA\fields.xlsx` with the contract reader in four worker processes (`OMP_THREAD_LIMIT=1`), and asserts sure precision of at least 0.95 over all sources. It skips with a reason when the variable, the sheet or Tesseract is missing. It prints counts only (per source: TP, FP, FN, sure right, sure wrong); the report goes to a temporary folder. Only such counts may be copied into committed docs, never file names, values or page text.
- Without real data: `.venv\Scripts\python -m pytest -q tests/accuracy/test_real_contracts.py` skips the real-data test and runs the same scoring on one generated contract.

**Searchers.** A searcher is any callable `(query, options) -> list[Location]`; a text provider is `(file, unit) -> str | None`. The demo uses `BaselineSearcher` (scans the truth texts, so it is a perfect extractor plus a simple search) and `truth_text_fn`. Its matching also normalises the forms the golden list asks for (number and date formats, spaces and dashes in codes, line-break hyphens), so it scores 100%; a plain substring search does not. From M2 on, the real `SearchService` replaces the baseline: wrap its search method in a `SearchFn`, pass it to `run_search` in place of `BaselineSearcher`, and read the text from the real extracted store. The rest of the harness stays unchanged.

## OCR setup (M3)

Full guide (setup, pipeline, validation, tuning, troubleshooting): [ocr-guide.md](ocr-guide.md). Short version:

OCR needs Tesseract and its language data. Developer setup on Windows:

1. `winget install --id UB-Mannheim.TesseractOCR` (installs to `C:\Program Files\Tesseract-OCR`; only `eng` and `osd` come with it).
2. Get `vie.traineddata`, `eng.traineddata` and `osd.traineddata` with `scripts/fetch_build_inputs.ps1` (SHA-256 checked, no admin rights needed; see [Build inputs and CI (M10)](#build-inputs-and-ci-m10)). Its `tessdata_fast` folder is the language data folder. For accuracy experiments with the larger models (`scripts/build.ps1 -TessdataModel best`), download the same three files from the `tessdata_best` repository of `tesseract-ocr` into a folder such as `%LOCALAPPDATA%\DocSearchDev\tessdata_best`; they are not pinned because the build uses `tessdata_fast`.
3. Set `TESSDATA_PREFIX` to the folder to use (user environment variable; open a new terminal afterwards). `tessdata_fast` is the working default until M3-T05 chooses by measurement.
4. Check: `tesseract --tessdata-dir <folder> --list-langs` lists `eng`, `osd`, `vie`.

Tests that need real OCR carry the `ocr` marker and skip when Tesseract or the language data is missing.

Every test under `tests/gui/` gets the `gui` marker automatically (`tests/gui/conftest.py`), so Qt tests run only in the `pytest gui` step of `scripts/check.ps1`. An autouse guard in `tests/conftest.py` fails a test that leaves threads, child processes or queued Qt thread-pool work running after a 2 s grace period: stop or join what a test starts (D-069).

## Desktop app look (M8)

- Colours, sizes, radii and fonts live only in `src/docsearch/gui/theme/` (`tokens.py` holds the frozen `Tokens`; `stylesheet.py` builds the Qt-free stylesheet; `apply_theme` in `theme/__init__.py` applies it). Change a look there, never with a colour literal in `gui/` (`tests/gui/test_theme.py` fails on one).
- Screenshots of every tab and dialog on a synthetic index: `.venv\Scripts\python .claude/skills/docsearch-gui-screenshot/scripts/gui_shots.py --out reports/screens` (see the skill's SKILL.md). Output is git-ignored; never commit it if it came from real data.
- `docsearch search --group` (default) prints one entry per file; `--no-group` prints one entry per page. The desktop Search tab always groups (M14-T25); the config key `group_by_file` is only read so that old files load.

## Troubleshooting
- Python 3.12 is required. If `py -3.12 --version` fails, install it with `winget install Python.Python.3.12`.
- Always run tools from `.venv`, not the global Python.

## Conventions
See [../CLAUDE.md](../CLAUDE.md) and [architecture.md](architecture.md).

**Commit messages** follow [Conventional Commits](https://www.conventionalcommits.org/) (D-089): `<type>(<scope>): <imperative summary>` (≤ 72 characters, lower-case, no final period), a blank line, a body wrapped at 72 that says what and why, then the trailer. Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, `style`, `revert`. Task commits are written by `commit_tool.py task <ID> --type <type>` with the task ID as scope, e.g. `feat(M12-T02): add agent tools`; other commits use an area scope, e.g. `docs(plan): add briefs for M12`, `chore(skills): …`. Full rules and examples: [docsearch-commit](../.claude/skills/docsearch-commit/SKILL.md#commit-messages).

**Versions** (D-091): the app version (`pyproject.toml`, `src/docsearch/__init__.py`, `build/installer.iss`) goes up in the task commit: `feat` raises the minor number, `fix` the patch number, other types leave it. `commit_tool.py task <ID> --bump major|minor|patch|none` overrides it. `version_tool.py show|check|bump` reads and sets it by hand. `tests/test_version_sync.py` keeps the three places equal. Details: [references/versioning.md](../.claude/skills/docsearch-commit/references/versioning.md).
