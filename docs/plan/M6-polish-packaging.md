# M6 – Polish and packaging

**Goal:** automatic updates, privacy hardening, the `accuracy-report` command, and a one-click offline installer.
**Gate:** clean install and full test run on a fresh Windows 8 GB machine with the network disconnected; firewall log shows zero outbound connections.
**Status:** Not started

## Tasks

- [x] **M6-T01 · Start-up check**
  - **Files:** `src/docsearch/services/indexing.py` (run kind `startup`), `src/docsearch/gui/app.py`
  - **Depends on:** M5-T01
  - **Do:** on app start, run a change check in the indexer process; setting to turn off.
  - **Done when:** test: file added while app closed is indexed on next start.
  - **Result:** 2026-12-05 – 2026-12-05 – start-up check: first indexer pass is run kind startup; setting startup_check (default on) with Settings checkbox; test: file added while closed is indexed on next start.

- [x] **M6-T02 · Folder watcher**
  - **Files:** `src/docsearch/scanning/watcher.py`
  - **Depends on:** M6-T01
  - **Do:** watchdog observer per root, debounced (e.g. 3 s), events only trigger a targeted change check (never trusted alone); handles root going offline.
  - **Done when:** create/modify/delete/rename picked up within seconds in tests.
  - **Result:** 2026-12-05 – 2026-12-05 – folder watcher (watchdog, 3 s debounce, offline roots retried); daemon runs a targeted watch pass; setting watch_folders with Settings checkbox; real-folder test sees create/modify/delete/rename within 5 s.

- [x] **M6-T03 · Nightly scheduled run and morning summary**
  - **Files:** `src/docsearch/platform/scheduler.py`, `src/docsearch/cli/commands/index_cmd.py` (`--scheduled`), `src/docsearch/gui/widgets/morning_summary.py`
  - **Depends on:** M6-T01
  - **Do:** register/unregister a per-user Task Scheduler task (`schtasks`); headless run writes a `runs` row; GUI shows a one-time morning summary.
  - **Done when:** `windows` marker test registers and removes the task.
  - **Result:** 2026-12-05 – 2026-12-05 – nightly task via schtasks (register/unregister/query), index --scheduled writes a nightly run, Settings checkbox + time; morning summary reuses the M5-T09 banner; windows test registers and removes a task.

- [x] **M6-T04 · Auto-pause when busy or on battery**
  - **Files:** `src/docsearch/platform/power.py`, `src/docsearch/jobs/control.py`
  - **Depends on:** M3-T07
  - **Do:** optional; CPU/battery check every N seconds → pause/resume workers.
  - **Done when:** unit tests with faked power state.
  - **Result:** 2026-12-05 – 2026-12-05 – optional auto-pause on battery/busy CPU (own thread, two-sample rule, never overrides user pause); settings checkbox + CPU limit; open: OcrPass ignores stop while paused.

- [x] **M6-T05 · Fuzzy toggle in GUI**
  - **Files:** `src/docsearch/gui/` (search view), `tests/gui/`
  - **Depends on:** M3-T10, M5-T03
  - **Do:** checkbox wired to fuzzy mode; tooltip in plain language.
  - **Done when:** parity test covers fuzzy queries.
  - **Result:** 2026-12-05 – 2026-12-05 – fuzzy checkbox + tooltip (vi/en) beside the Match box; parity covers 10 fuzzy queries incl. dropped diacritics.

- [x] **M6-T06 · `accuracy-report` command**
  - **Files:** `src/docsearch/services/accuracy.py`, `src/docsearch/cli/commands/accuracy_cmd.py`
  - **Depends on:** M0-T10, M2-T10
  - **Do:** run a golden list file against the live index on the user's PC; write report; never print document text beyond snippets.
  - **Done when:** CLI test with generated golden list.
  - **Result:** 2026-12-05 – 2026-12-05 – accuracy-report command (services/accuracy.py + CLI), exit codes 0/1/2/3, no snippets on console; completeness target not yet on live index.

- [x] **M6-T07 · DPAPI index encryption – measure and decide**
  - **Files:** `src/docsearch/platform/dpapi.py`, `docs/decisions.md`
  - **Depends on:** M2-T10
  - **Do:** prototype the options (e.g. SQLCipher-style page encryption with a DPAPI-protected key vs encrypted file at rest); measure search speed and indexing cost; recommend default.
  - **Done when:** decision logged with numbers.
  - **Result:** 2026-12-05 – 2026-12-05 – dpapi helper + benchmark; decision D-057: keep plain index in 1.0, document BitLocker; numbers logged.

- [x] **M6-T08 · Privacy hardening**
  - **Files:** `src/docsearch/common/paths.py`, `tests/test_privacy.py`
  - **Depends on:** M5-T08
  - **Do:** data dir ACL restricted to current user; test that logs never contain indexed text (index a canary word, grep logs); SumatraPDF update check disabled via its settings; "Delete index" works.
  - **Done when:** privacy tests pass.
  - **Result:** 2026-12-05 – 2026-12-05 – data dir ACL restricted, Delete index removes db/copies/caches/logs, canary privacy tests pass; SumatraPDF update check not disabled (no verified option) – open, see changelog.

- [x] **M6-T09 · PyInstaller build**
  - **Files:** `build/docsearch.spec`, `scripts/build.ps1`
  - **Depends on:** M5-T13
  - **Do:** onedir build; bundle tessdata `vie` + `eng` (model chosen in M3-T05) and wire `Settings.tessdata_model` + the bundled folder into OCR settings (D-041; today only `TESSDATA_PREFIX` is read), fonts, i18n; exclude `docsearch_testkit`, QtWebEngine, network modules; size report. Ship `LICENSE`, `THIRD_PARTY_NOTICES.md` and dependency licence texts (PyMuPDF AGPL-3.0, Tesseract/tessdata Apache-2.0, PySide6 LGPL-3.0) per D-009.
  - **Done when:** built exe runs `--help`, `search`, GUI on a machine without Python.
  - **Result:** 2026-12-05 – 2026-12-05 – PyInstaller onedir build (DocSearch.exe + docsearch-cli.exe, Tesseract + vie/eng bundled, licences), build.ps1 smoke checks pass, 470 MB; D-058; real no-Python machine left for the gate.

- [x] **M6-T10 · Installer**
  - **Files:** `build/installer.iss` (Inno Setup)
  - **Depends on:** M6-T09
  - **Do:** shortcuts, tray autostart option, outbound-block firewall rule (`netsh advfirewall`), scheduled task, uninstall asks whether to delete index and copies.
  - **Done when:** install/uninstall tested on a clean VM.
  - **Result:** 2026-12-05 – 2026-12-05 – installer script + driver + 21 static tests, app gets --tray (start hidden); NOT compiled (no Inno Setup here) and not clean-VM tested – pending owner/gate.

- [ ] **M6-T11 · Gate: fresh machine, offline**
  - **Depends on:** M6-T01 … M6-T10
  - **Do:** skill `docsearch-milestone-gate` on a fresh Windows 8 GB VM with network disconnected: install, index sample set, full suite, accuracy report, Resource Monitor + firewall log review.
  - **Done when:** all pass; zero outbound connections; release notes in changelog.
  - **Result:** _–_
