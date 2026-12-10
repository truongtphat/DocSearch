# M10 – Installer build in GitHub CI

**Goal:** GitHub builds and compiles `DocSearch-Setup.exe` on its own Windows machines, so the installer no longer depends on one PC. Every build input is downloaded from its official source and refused unless its SHA-256 matches the pinned value. Owner request (D-075).
**Gate:** `scripts/fetch_build_inputs.ps1` downloads every input of `build/build-inputs.json` into an empty folder and all hashes match (a wrong hash stops it with a clear message and keeps no file); `scripts/build.ps1` and `scripts/installer.ps1` with exactly those inputs print BUILD OK and INSTALLER OK; the workflow tests pass (triggers `M*-done` tags + manual, actions pinned to commit SHAs, read-only token, no secrets, artifact = installer + SHA-256, 90 days); `requirements-dev.lock` installs the exact packages of the build; `scripts/check.ps1` passes. After the `M10-done` push, the first GitHub run is watched and its result reported (a failure becomes a fix task in the next push).
**Status:** Done (2026-12-07)

## Design (D-075)

```
tag M*-done / Run workflow ──► windows runner
   checkout · Python 3.12 · .venv from requirements-dev.lock + pip install -e . --no-deps
   scripts/fetch_build_inputs.ps1 -Dest inputs -Install      (download, SHA-256, install tools)
   scripts/build.ps1 -TessdataDir … -TesseractDir … -SevenZipDir … -SumatraInstaller …   → BUILD OK
   scripts/installer.ps1                                       → dist\DocSearch-Setup.exe + installer.sha256.txt
   upload-artifact (90 days)
```

- **Inputs manifest** `build/build-inputs.json`: one entry per input – `name`, `version`, `url` (official source only), `sha256`, `kind` (`file`, `msi-extract`, `nsis-install`, `inno-install`), `target` (folder or file name under `-Dest`).
- **Fetch script:** downloads to `<name>.part`, checks the SHA-256, renames; an existing file with the right hash is kept (idempotent); a mismatch deletes the download and exits 1 naming the input. `msi-extract` (7-Zip) extracts with `msiexec /a` (no install) and copies `7z.exe`, `7z.dll`, `License.txt`. With `-Install` (CI only): Tesseract `/S /D=<dir>`, Inno Setup `/VERYSILENT /SUPPRESSMSGBOXES /CURRENTUSER`. Prints the `build.ps1` arguments to use.
- **Workflow security:** `permissions: contents: read`; `uses:` pinned to full commit SHAs with the version in a comment; no `secrets.*`; `concurrency` per ref.

## Tasks

- [x] **M10-T01 · Pinned build inputs and the fetch script**
  - **Files:** `build/build-inputs.json`, `scripts/fetch_build_inputs.ps1`, `tests/test_build_inputs.py`, `requirements-dev.lock`
  - **Depends on:** M9-T05
  - **Do:** as in the design; the manifest holds SumatraPDF 3.6.1, 7-Zip 26.06 (x64 msi), Tesseract 5.4.0.20240606, Inno Setup 6.7.3 and the `eng`/`vie`/`osd` fast language data at a pinned commit; refresh `requirements-dev.lock` from the build venv.
  - **Done when:** tests check the manifest (https, allowed hosts, 64-hex hashes, versions equal the notices' versions, unique names) and the script text (hash check before rename, mismatch exits 1, no secrets); `scripts/check.ps1` passes. → D-075
  - **Result:** 2026-12-07 – build-inputs.json (7 pinned inputs, URL + SHA-256) and fetch_build_inputs.ps1 (verified download, mismatch → FETCH FAILED and no file, MSI extract, -Install for CI, GITHUB_PATH); tried live: all 7 verified, wrong hash refused; lock refreshed; notices versions fixed. CHECK OK. Review: 1 round. → D-075

- [x] **M10-T02 · The GitHub workflow**
  - **Files:** `.github/workflows/installer.yml`, `tests/test_ci_workflow.py`
  - **Depends on:** M10-T01
  - **Do:** as in the design.
  - **Done when:** tests parse the YAML and check triggers, pinned SHAs, permissions, no secrets, the build/installer steps and the artifact (paths, 90 days, error when missing); `scripts/check.ps1` passes. → D-075
  - **Result:** 2026-12-07 – installer.yml (M*-done tags + manual; read-only; pinned SHAs; venv from lock → fetch -Install → build → installer → artifact 90 days); 18 workflow tests. Orchestrator fix: stop the Python step at the first failing native command. CHECK OK. Review: 1 round. → D-075

- [x] **M10-T03 · Developer and public docs**
  - **Files:** `docs/dev-guide.md`, `README.md`
  - **Depends on:** M10-T02
  - **Do:** dev guide: "Build inputs and CI" (the manifest, the fetch script, how to update an input and its hash, how to run the workflow and download the artifact); the local build section points to the fetch script instead of manual downloads. README "For developers": one line about the CI build; status line unchanged (no download yet).
  - **Done when:** docs match the files; `scripts/check.ps1` passes. → D-075
  - **Result:** 2026-12-07 – dev guide section Build inputs and CI (fetch, update an input, lock, workflow, artifact); build and OCR setup point to the fetch script; README developer line. Orchestrator fixes: Inno Setup winget line, tessdata_best kept for experiments. Review: 1 round. → D-075

- [x] **M10-T04 · Gate: installer build in CI**
  - **Files:** `docs/plan/M10-ci-installer.md`, `docs/plan/README.md`, `README.md`
  - **Depends on:** M10-T03
  - **Do:** run the fetch script into an empty folder; build and compile with exactly those inputs; run `docsearch-milestone-gate`; after the push, watch the first GitHub run and record its result.
  - **Done when:** every point of the gate above holds.
  - **Result:** 2026-12-07 – every local gate point holds (report above): 7/7 inputs verified, wrong hash refused, BUILD OK + INSTALLER OK from fetched inputs, lock venv imports, CHECK OK; first GitHub run follows the push. → D-075

- [x] **M10-T05 · Fix the first GitHub run (Tesseract install, readable failures)**
  - **Files:** `scripts/fetch_build_inputs.ps1`, `tests/test_build_inputs.py`
  - **Depends on:** M10-T04
  - **Do:** the first run (tag `M10-done`) stopped at `FETCH FAILED at: tesseract (tesseract.exe not found in D:\a\_temp\inputs\tesseract after install)`: the installer ignored `/D` or finished in a second process. Wait up to 2 minutes for `tesseract.exe` in the target, Program Files or the registered `InstallDir`, check it reports the pinned version, copy it into the target. Report every failure as a workflow annotation (readable without signing in), turn any unexpected error into `FETCH FAILED`, retry downloads 3 times, print a line per input.
  - **Done when:** tests cover each point; the find/version/copy logic works against the Tesseract installed on the build PC; `scripts/check.ps1` passes; the next GitHub run passes. → D-075
  - **Result:** 2026-12-07 – Tesseract found in target, Program Files or registered InstallDir (waits 2 min), pinned version checked, copied into place; failures as workflow annotations; unexpected errors reported; 3 download attempts; progress lines; 3 new tests; CHECK OK. GitHub re-run follows the owner-approved push. → D-075

- [x] **M10-T06 · Draft GitHub release of the installer**
  - **Files:** `.github/workflows/installer.yml`, `tests/test_ci_workflow.py`, `docs/dev-guide.md`, `docs/roadmap.md`, `docs/plan/README.md`, `README.md`
  - **Depends on:** M10-T05
  - **Do:** owner request after the first passed GitHub build: a `release` job (after a passed build; milestone tag, or manual run with the new **Make a draft release** box ticked) creates a **draft** release with `DocSearch-Setup.exe` and `installer.sha256.txt`; the owner publishes it. Only that job gets `contents: write`; it runs no project code; values reach its script only via `env`; `actions/download-artifact` pinned to a commit SHA.
  - **Done when:** workflow tests cover the trigger, permissions, draft, files and no-injection points; `scripts/check.ps1` passes; a manual run with the box ticked leaves a draft release on GitHub. → D-076
  - **Result:** 2026-12-08 – Draft GitHub release: a release job after a passed build (milestone tag, or manual run with 'Make a draft release' ticked) creates a draft with DocSearch-Setup.exe and installer.sha256.txt for the owner to publish; only that job may write, runs no project code, values via env; 5 new workflow tests; CHECK OK. GitHub run follows the owner-approved push. → D-076

- [x] **M10-T07 · Always-on diagnostic log, resource metrics and usage in the app**
  - **Files:** `src/docsearch/common/logging.py`, `src/docsearch/services/diagnostics.py`, `src/docsearch/cli/app.py`, `src/docsearch/cli/context.py`, `src/docsearch/cli/output.py`, `src/docsearch/gui/app.py`, `src/docsearch/gui/indexer_process.py`, `src/docsearch/services/daemon.py`, `src/docsearch/services/indexing.py`, `src/docsearch/scanning/walker.py`, `src/docsearch/services/metrics.py`, `src/docsearch/platform/resources.py`, `src/docsearch/platform/power.py`, `src/docsearch/config/settings.py`, `src/docsearch/config/loader.py`, tests, `docs/user-guide.md`, `docs/user-guide.vi.md`
  - **Depends on:** M10-T06
  - **Do:** owner request after an install on a second PC indexed no files with no visible reason: the desktop app, the CLI and the background indexer always log to the app data folder; start-up details and source-folder states; skipped hidden/system folders; per-folder and run totals; command errors, failed passes and uncaught errors with tracebacks; indexer start command and exit code. Daily files kept 30/90/120 days (`log_keep_days`, default 90), 20 MB INFO cap a day. RAM and CPU metrics lines (start, every 5 minutes, after each pass, stop) and run duration and speed. The Activity page shows DocSearch's memory and CPU use and the PC's load (owner request). No document text, no search words.
  - **Done when:** tests cover the always-on CLI log (start, folders, totals, no search words), error tracebacks with their cause, the skipped-folder line, uncaught errors in the program and in threads, the indexer exit code, an unwritable log folder, daily files, the size cap, deleting old files, `log_keep_days`, the metrics line and sampler, the daemon's metrics calls, and the Activity page's resource tile (wording, first reading, refresh only while shown); `scripts/check.ps1` passes. → D-077
  - **Result:** 2026-12-10 – always-on daily log `<data>/logs/docsearch-YYYY-MM-DD.log` for app, CLI and indexer (process id per line; opened per record; 20 MB INFO cap a day; deleted after `log_keep_days` 30/90/120, default 90); metrics lines with RAM, peak, private bytes, CPU share and machine load (`platform/resources.py`, `services/metrics.py`), run duration and files per second; Activity page tile with DocSearch's memory and CPU share and the PC's load, every 2 s while shown (`ResourceMonitor`); start-up and source-folder lines (`services/diagnostics.py`); skipped hidden/system folders and files; folder and run totals; the file where a run stopped; tracebacks for command errors, failed passes and uncaught errors; indexer start and exit code; tests use a temporary data folder by default; user guide EN + VI §11. → D-077

- [x] **M10-T08 · Scan folders marked system; no stop when two indexers meet**
  - **Files:** `src/docsearch/scanning/walker.py`, `src/docsearch/services/indexing_writes.py`, `src/docsearch/services/indexing.py`, `src/docsearch/cli/commands/index_cmd.py`, tests, `docs/user-guide.md`, `docs/user-guide.vi.md`
  - **Depends on:** M10-T07
  - **Do:** on a second PC the installed app indexed 0 files. Folders that Windows marks *system* (often folders with a custom icon) were skipped with everything inside, silently. After the mark was removed by hand, `docsearch-cli index` stopped with `file cannot be added (duplicate path or unknown root)`: the app's background indexer had saved the same file first. Fix: skip only *hidden* folders and files (Windows' protected files are hidden and system, so they stay skipped); when a new file already has a row (added by another indexer meanwhile), update that row instead of failing, also for a moved file; `docsearch index` refuses to run while the app's indexer runs and says to use **Update now**; the log warns when a source folder holds no indexed file.
  - **Done when:** tests reproduce each case (a system-marked folder with a nested PDF is indexed; a hidden folder is still skipped and logged; a row added between detection and write is updated, not duplicated, for new and moved files; the CLI refuses while the indexer runs; the empty-folder warning); the packaged build indexes a system-marked tree; `scripts/check.ps1` passes. → D-078
  - **Result:** 2026-12-10 – walker skips only hidden entries (system-marked folders and files are scanned); the writer reuses a row another indexer added meanwhile (new, failed and moved files); `docsearch index` refuses while the app's indexer runs; log warning for a folder with no indexed file; user guide EN + VI §11. The packaged CLI indexed a PDF under a system- and read-only-marked folder and skipped and logged a hidden folder. → D-078

- [x] **M10-T09 · App icon**
  - **Files:** `src/docsearch/gui/icons.py`, `src/docsearch/gui/theme/tokens.py`, `src/docsearch/gui/tray.py`, `src/docsearch/gui/app.py`, `scripts/make_app_icon.py`, `scripts/build.ps1`, `scripts/installer.ps1`, `build/build_config.py`, `build/docsearch.spec`, `build/installer.iss`, `.gitignore`, tests
  - **Depends on:** M10-T08
  - **Do:** owner request: the app has no icon (PyInstaller's default on the programs, Qt's default on the window, plain coloured dots in the tray). Draw one icon in code: a white page with a folded corner and a magnifying glass on a blue rounded square (theme colours, readable at 16 px). Use it as the window icon, in the tray with a small dot in the corner in the state colour, on `DocSearch.exe` and `docsearch-cli.exe`, and for the setup program and its shortcuts. The build draws a multi-size `.ico` (16–256 px) into the git-ignored `build/icon/`; no image file is committed.
  - **Done when:** tests check the icon at every size (size, transparent corners, background colour, page drawn), each tray state's dot colour, the `.ico` from `scripts/make_app_icon.py` (all sizes), the spec's `icon=` on both programs, the installer's `SetupIconFile`, the git-ignore line, and that the app sets a window icon; the packaged programs show the icon; `scripts/check.ps1` passes. → D-079
  - **Result:** 2026-12-10 – app icon drawn in code (white page + magnifier on a blue rounded square, `icon_*` tokens) for the window, the tray (with a status dot) and both programs; `scripts/make_app_icon.py` writes a 9-size `.ico` to the git-ignored `build/icon/`, used by `build.ps1` (PyInstaller `icon=`) and `installer.ps1` (`SetupIconFile`); no image committed. The packaged build shows the icon on DocSearch.exe, docsearch-cli.exe and DocSearch-Setup.exe. → D-079

## Gate result (2026-12-07)

| Criterion | Measured | Pass |
| --- | --- | --- |
| Fetch into an empty folder, all hashes match | `fetch_build_inputs.ps1 -Dest <empty folder>`: 7 of 7 inputs downloaded from their official sources and verified → FETCH OK | yes |
| Wrong hash stops with a clear message and keeps no file | manifest copy with a wrong hash for one input → `FETCH FAILED at: tessdata-vie (SHA-256 mismatch …)`, exit 1, 0 files left | yes |
| Build and installer from exactly those inputs | `build.ps1` with the printed arguments (Tesseract 5.4.0.20240606 installed on the build PC) → BUILD OK; `installer.ps1` → INSTALLER OK, `DocSearch-Setup.exe` 135.2 MB + `installer.sha256.txt` | yes |
| Workflow tests | triggers (`M*-done` tags + manual), read-only token, no secrets, actions pinned to commit SHAs, fetch → build → installer → artifact (installer + SHA-256, 90 days, error when missing): `tests/test_ci_workflow.py` passes | yes |
| Lock installs the build's packages | fresh venv from `requirements-dev.lock` + `pip install -e . --no-deps` imports docsearch, PySide6 6.12.1, PyInstaller 6.22.3, pymupdf | yes |
| Full checks | `scripts/check.ps1` → CHECK OK | yes |
| First GitHub run | starts with the `M10-done` push; result recorded in STATE and reported to the owner | after push |

Retrospective: the build inputs, placed by hand for M9, are now one pinned list and one script, used the same way on GitHub and on a developer PC. Repeated this milestone: computing hashes and checking pinned versions by hand – now covered by `tests/test_build_inputs.py`; no new skill needed. Skills checked: `docsearch-commit` push triggers the workflow through the tag it already creates; the others still match the code.
