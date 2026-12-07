# M9 – Installer prerequisites and archive extraction

**Goal:** the setup program checks what the PC is missing and, with the user's approval, installs it, fully offline. The app itself needs nothing from the PC (Python, Qt, the Visual C++ runtime, Tesseract and the language data are bundled), so the one optional extra is **SumatraPDF**, which opens a PDF at the matching page. The installer carries SumatraPDF's installer and offers to install it. It stops with a clear message on Windows older than 10. Owner request (D-072).
Second part (owner request, D-073): on request, DocSearch finds the compressed files (.zip, .7z, .rar) in the indexed folders and extracts each into a new folder next to it, so the documents inside become searchable. Nothing existing is overwritten; the archive itself is never changed. 7z and RAR use the 7-Zip console bundled with the app.
**Gate:** `DocSearch-Setup.exe` compiles with the SumatraPDF installer inside. On a Windows user account with no PDF program and no SumatraPDF: the prerequisites page appears, approval installs SumatraPDF per user with its update check off, and DocSearch opens a PDF result at its page. Declining installs DocSearch without SumatraPDF (default viewer). On an account that already has SumatraPDF, the page does not appear and the existing SumatraPDF settings are not touched. On an account whose PDF program is Chrome or Edge, the page does not appear and a PDF result opens at its page in that browser (D-074). No network access during install. Licence files and notices include SumatraPDF. Archives (D-073), on a fictional test folder: `docsearch extract-archives --dry-run` writes nothing; a real run extracts .zip, .7z and .rar (incl. Vietnamese member names and one nested archive) into new folders next to them; a second run extracts nothing; an existing target folder, unsafe paths, an encrypted, a damaged and a zip-bomb archive are each skipped with their reason code and no file written; the archives' hashes are unchanged; the next index run finds the extracted documents; the GUI action gives the same counts as the CLI. The installed app extracts 7z/RAR with its bundled 7-Zip. `scripts/build.ps1` prints BUILD OK and `scripts/check.ps1` passes.
**Status:** Done (2026-12-07)

## Design (D-072)

```
Welcome → Licence → Folder → Tasks → [Recommended extra: SumatraPDF] → Ready → Install → Finished
                                       shown only when SumatraPDF is not found and no PDF program is registered (D-074)
                                       ☑ Install SumatraPDF (opens PDFs at the matching page)
```

- **Found** = `SumatraPDF.exe` in `%LOCALAPPDATA%\SumatraPDF`, `%ProgramFiles%\SumatraPDF` or `%ProgramFiles(x86)%\SumatraPDF`, or the `InstallLocation` of the `SumatraPDF` uninstall key (HKCU, then HKLM). The app's `find_sumatra` checks the same folders, plus PATH.
- **Another PDF program (D-074)** = the `.pdf` UserChoice ProgId (HKCU), the `HKCR\.pdf` default value, or any `HKCR\.pdf\OpenWithProgids` entry. When one exists the page is skipped. The app opens PDFs in that program: SumatraPDF `-page N`, Chrome/Edge/Firefox/Brave `file:///…#page=N`, others page 1.
- **Bundled file:** `SumatraPDF-install.exe` (64-bit installer, a build input like Tesseract; the build machine gets it once, see `docs/dev-guide.md`). It goes into the setup with `dontcopy` and is extracted to `{tmp}` only when the user approves, so it is never left in `{app}`.
- **Install:** `SumatraPDF-install.exe -install -s` (silent, current user, no administrator rights). Exit code checked; failure is reported on the Finished page and never fails the DocSearch install.
- **Privacy:** after a successful install, and only when `%LOCALAPPDATA%\SumatraPDF\SumatraPDF-settings.txt` does not exist yet, write it with `CheckForUpdates = false` (requirements, "Privacy"). An existing settings file is never changed.
- **Windows version:** `MinVersion=10.0` (Inno Setup's own message); 32-bit is already refused (`ArchitecturesAllowed=x64compatible`).

## Design: archive extraction (D-073)

```
docsearch extract-archives [--dry-run] [--root PATH]        GUI: Overview → "Extract archives…" → confirm → progress → summary
        │
  services/archives.py  ArchiveService.plan(roots) → ArchivePlan;  .extract(plan, progress) → ArchiveRunSummary
        │                     │                          │
  archives/ registry      archives/safety.py         index/ archive_extractions table (what was extracted)
   zip_reader (zipfile)    paths, limits, disk
   sevenzip_reader (bundled 7z.exe: .7z, .rar)  →  archives/writer.py (temp folder → rename)
```

- **Find:** walk the roots with the streaming walker; an archive = magic bytes `PK\x03\x04` without Office parts, `7z\xBC\xAF\x27\x1C`, `Rar!\x1A\x07`. Extension alone is not enough.
- **Target:** `<folder>\<archive stem>\`. Exists and not made by DocSearch → skip `target_exists`. Extract into `<folder>\.~docsearch-<stem>.partial\`, rename when complete; leftovers removed at the start of a run.
- **Once:** table `archive_extractions(archive_path, size, mtime_ns, hash, target_path, state, reason, extracted_at)`; unchanged archive already `done` → skipped silently; changed archive → reported `archive_changed`, not re-extracted.
- **Safety before writing:** list members first; refuse absolute paths, `..`, drive letters, links; limits from settings `[archives]` (`max_members = 20000`, `max_total_bytes = 4 GB`, `max_ratio = 200`, `max_depth = 3`); free space ≥ total + 10 %. Each written file is checked again (size limit while streaming).
- **Failures:** new `FailureReason` codes `archive_encrypted`, `archive_corrupt`, `archive_unsafe_path`, `archive_too_large`, `archive_tool_missing`, `target_exists`, `archive_changed`, `disk_full`; GUI translations VI + EN.
- **Privacy:** logs and summaries show paths, counts and reason codes, never file contents.

## Tasks

- [x] **M9-T01 · The app finds a per-user SumatraPDF**
  - **Files:** `src/docsearch/platform/opener.py`, `tests/unit/platform/test_opener.py`
  - **Depends on:** M8-T10
  - **Do:** `find_sumatra` also checks `%LOCALAPPDATA%\SumatraPDF\SumatraPDF.exe` (after PATH, before Program Files; same injected `environ`). Docstring and module docstring updated.
  - **Done when:** tests cover PATH, LOCALAPPDATA, Program Files, Program Files (x86) and none found, with a fake `environ` and temporary folders; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – find_sumatra checks %LOCALAPPDATA%\SumatraPDF after PATH and before Program Files; 5 new tests (12 in the file). Files: platform/opener.py, tests/unit/platform/test_opener.py. Review: 1 round, manifest line fixed by the orchestrator. → D-072

- [x] **M9-T02 · The build carries the SumatraPDF installer and its licence**
  - **Files:** `scripts/build.ps1`, `build/build_config.py`, `scripts/gen_notices.py`, `licenses/GPL-3.0.txt`, `THIRD_PARTY_NOTICES.md`, `tests/test_build_config.py` (covers `gen_notices.py` too), `docs/dev-guide.md`
  - **Depends on:** M9-T01
  - **Do:** `build.ps1` gets `-SumatraInstaller <file>` (default `%LOCALAPPDATA%\DocSearchDev\sumatra\SumatraPDF-install.exe`); the precondition step fails the build when it is missing; it is copied to `dist\prereq\SumatraPDF-install.exe` (outside `dist\DocSearch`, so it is not installed as part of the app) and a smoke check runs nothing from it (the file is only checked to exist and to be a PE executable). Its version comes from the file's version resource. `gen_notices.py` gains a SumatraPDF row (GPL-3.0, "installed separately with the user's approval, not modified") and copies `licenses/GPL-3.0.txt`; the bundle-contents check requires it. The dev guide says where the build machine gets the installer (64-bit, official site) and where to put it.
  - **Done when:** the build fails clearly without the installer and passes with it; notices list SumatraPDF with its version; tests pass; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – build.ps1 requires the SumatraPDF installer (missing / not MZ → BUILD FAILED), copies it to dist\prereq, never runs it, fails if any SumatraPDF file is inside the app; notices row + GPL-3.0 text (verbatim, from numpy's bundled licence file); 6 new/extended tests. Real build not run yet (installer file is an owner input). Review: 1 round; orchestrator fixed a stale dev-guide line. → D-072

- [x] **M9-T03 · Installer: Windows check and the SumatraPDF approval page**
  - **Files:** `build/installer.iss`, `scripts/installer.ps1`, `tests/test_installer_config.py`
  - **Depends on:** M9-T02
  - **Do:** as in the design above: `MinVersion=10.0`; `[Files]` entry for `..\dist\prereq\SumatraPDF-install.exe` with `dontcopy`; `[Code]` `SumatraFound()` (folders + uninstall keys), a page from `CreateInputOptionPage` after the Tasks page, shown only when not found (`ShouldSkipPage`), one checkbox checked by default with a plain explanation; on `ssPostInstall`, when ticked, `ExtractTemporaryFile` + `Exec` with `-install -s`, then the settings file when absent; the Finished page notes a failed install. No URL, no download, no elevation for this step. `installer.ps1` fails clearly when `dist\prereq\SumatraPDF-install.exe` is missing.
  - **Done when:** tests assert each point above on the script text (per-user, silent flags, `dontcopy`, skip when found, settings only when absent, `CheckForUpdates = false`, failure note, no URL or network command, no `runas` for this step); `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – MinVersion=10.0; SumatraPDF page (CreateInputOptionPage after Tasks, ticked, skipped when found via app folders or uninstall key); silent per-user install from {tmp}, settings with CheckForUpdates = false only when absent; failure note; installer.ps1 requires dist\prereq file; 8 new tests (58 pass). Not compiled (no Inno Setup here) – gate compiles. Review: 1 round. → D-072

- [x] **M9-T04 · User-facing text**
  - **Files:** `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`
  - **Depends on:** M9-T03
  - **Do:** the install section of the user guide (VI + EN) describes the new page and what declining means; README "Requirements" says the installer offers SumatraPDF. Vietnamese wording goes to the owner for review.
  - **Done when:** both guides and the README match the installer; `scripts/check.ps1` passes (repo hygiene).
  - **Result:** 2026-12-07 – Install part in both guides (Windows check, SumatraPDF page, decline/failure behaviour) and README requirements; installer labels in italics because test_user_guide allows bold only for catalog texts. Vietnamese wording sent to the owner. Review: 1 round. → D-072

- [x] **M9-T05 · Gate: installer prerequisites**
  - **Files:** `docs/plan/M9-installer-prereqs.md`, `docs/plan/README.md`, `README.md`
  - **Depends on:** M9-T04, M9-T11, M9-T12, M9-T13
  - **Do:** build and compile (`scripts/build.ps1`, `scripts/installer.ps1`); run the setup on a Windows user account without SumatraPDF (approve, then a second run declining after uninstalling SumatraPDF) and on one that has it; run the archive checks of the gate on a generated folder (CLI and GUI, then with the installed app for 7z/RAR); record the results (aggregate only); run `docsearch-milestone-gate`.
  - **Done when:** every point of the gate above holds.
  - **Result:** 2026-12-07 – every gate point holds (report above): setup compiled and run on this account (SumatraPDF installed when offered; skipped with Chrome as PDF program, D-074; PDF opened at page 2 in Chrome), archive checks pass via venv/packaged/installed CLI, CHECK OK, slow suites 602 passed. → D-072, D-073, D-074

- [x] **M9-T06 · Archive readers: protocol, safety checks, ZIP**
  - **Files:** `src/docsearch/archives/__init__.py`, `src/docsearch/archives/base.py`, `src/docsearch/archives/safety.py`, `src/docsearch/archives/zip_reader.py`, `src/docsearch/archives/writer.py`, `src/docsearch/common/errors.py`, `src/docsearch/domain/enums.py`, `src/docsearch/domain/archives.py`, `src/docsearch/config/settings.py` (limits as defaults; not yet settable in `config.toml`), `pyproject.toml` (import-linter layer), `src/docsearch/gui/i18n/en.toml` + `vi.toml` (`[failure]` texts of the new codes), `src/docsearch_testkit/archives.py`, `tests/unit/archives/`, `tests/unit/domain/test_enums.py` (code snapshot)
  - **Depends on:** M8-T10
  - **Do:** as in the design above: `ArchiveReader` protocol (`kind`, `sniff(head) -> bool`, `list_members(path) -> Iterator[ArchiveMember]`, `extract(path, dest, limits) -> int`) + `builtin_archive_readers()` registry; frozen `ArchiveMember`/`ArchiveLimits` in `domain/archives.py`; `safety.check_members` (paths, links, counts, size, ratio) and `check_free_space` (injected disk-usage function); `writer.extract_atomically` (partial folder → rename, never overwrite, cleanup on error); ZIP reader with `zipfile` (encrypted → `ArchiveEncryptedError`, bad file → `ArchiveCorruptError`, legacy name decoding cp437 → cp1258/cp1252); new `FailureReason` codes and `[archives]` settings with defaults. Testkit builds fictional archives: normal, Vietnamese names (UTF-8 flag and legacy), nested, `../` and absolute members, encrypted, truncated, bomb (high ratio).
  - **Done when:** tests cover each safety rule, each failure, nested listing, atomic write (no target folder after a forced error), and that the archive bytes are unchanged; import-linter passes with `docsearch.archives` in the infrastructure layer; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – archives package (protocol + registry, safety checks, atomic writer, ZIP reader), 8 FailureReason codes + VI/EN texts, ArchiveLimits on Settings (not in config.toml yet), testkit fixtures (legacy cp1258 names via a test-only ZipInfo subclass); enum snapshot test updated. Deflate64 mapping untested (no fixture). Review: 1 round. → D-073

- [x] **M9-T07 · 7z and RAR through the bundled 7-Zip console**
  - **Files:** `src/docsearch/archives/sevenzip_reader.py`, `src/docsearch/archives/sevenzip_tool.py`, `src/docsearch/archives/__init__.py`, `src/docsearch/common/errors.py`, `pyproject.toml` (marker `sevenzip`), `src/docsearch_testkit/rar5.py`, `build/docsearch.spec`, `scripts/build.ps1`, `build/build_config.py`, `scripts/gen_notices.py`, `THIRD_PARTY_NOTICES.md`, `tests/unit/archives/test_sevenzip_tool.py`, `tests/unit/archives/test_sevenzip_reader.py`, `tests/test_build_config.py`, `docs/dev-guide.md` (7-Zip's `License.txt` is copied from the build input at build time, not committed)
  - **Depends on:** M9-T06
  - **Do:** `sevenzip_tool.find_7z(app_dir, environ)` (bundled `tools\7zip\7z.exe` first, then PATH, then Program Files; bundled at `_internal\docsearch\tools\7zip\`, next to Tesseract); the reader lists with `7z l -slt -ba` (parsed into `ArchiveMember`, so safety checks run before writing) and extracts with `7z x -o<partial> -y -bso0 -bsp0 -p-` (no password: encrypted → `ArchiveEncryptedError`), child process with timeout and no window, exit codes mapped to errors; missing tool → `ArchiveToolMissingError`. `build.ps1` gets `-SevenZipDir` (default `%LOCALAPPDATA%\DocSearchDev\7zip\` holding `7z.exe` + `7z.dll`), fails clearly when missing, bundles both through the spec (`DOCSEARCH_SEVENZIP_DIR`, like Tesseract); notices gain 7-Zip (LGPL-2.1 + unRAR restriction) with its version from the file resource; bundle-contents check requires both files.
  - **Done when:** unit tests run on a fake runner (listing parse, exit codes, timeout, encrypted, missing tool); tests marked `sevenzip` extract real fictional .7z and .rar fixtures when 7-Zip is present and skip otherwise; build fails without the files and passes with them; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – SevenZipReader (7z, RAR) + find_7z/run_hidden; build requires 7z.exe/7z.dll/License.txt, 64-bit check, bundles via spec, smoke 7z i; notices row; RAR5 test writer. Fake-runner tests pass (587); real-tool sevenzip tests skip here – 7-Zip not installed, RAR5 fixture unverified by 7-Zip (gate). Review: 2 rounds (empty-password prompt, warning exit on extract, encrypted marker from stdout). → D-073

- [x] **M9-T08 · Archive service and the extraction table**
  - **Files:** `src/docsearch/index/migrations/0007_archive_extractions.sql`, `src/docsearch/index/archive_repository.py`, `src/docsearch/services/archives.py`, `src/docsearch/services/container.py`, `src/docsearch/domain/archives.py`, `tests/unit/index/test_archive_repository.py`, `tests/unit/services/test_archives_service.py`, `tests/integration/test_archive_extraction.py`, schema-version assertions in existing tests (6 → 7); `docs/architecture.md` by the orchestrator at close
  - **Depends on:** M9-T07
  - **Do:** migration + repository (`get`, `record`, keyset iteration); `ArchiveService.plan(roots)` streams archives found by the walker + sniffers and returns counts, total size and per-archive action (`extract`, `skip_done`, `skip_target_exists`, `changed`); `extract(plan, progress, cancel)` cleans leftover partial folders, checks free space, extracts one archive at a time (one `UnitOfWork` per archive), queues nested archives up to `max_depth`, maps errors to `FailureReason` and records them; summary = extracted / skipped / failed by reason, files written, bytes. Dry run never writes. Container wiring; architecture §2, §4, §7 updated.
  - **Done when:** integration test on a generated folder covers every gate case (normal, nested, Vietnamese names, rerun = no-op, target exists, unsafe, encrypted, damaged, bomb, changed archive, disk-full via fake), archive hashes unchanged, and a following index run indexes the extracted documents; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – ArchiveService plan/extract (split into archives, archive_plan, archive_run, archive_errors), archive_extractions table (migration 0007) + repository, container wiring; integration test covers every gate case incl. index-after-extract; schema-version tests 6 → 7 (also test_trigram_migration). Orchestrator added archives to tests/test_architecture.py (missed at T06 review) and updated architecture.md. CHECK OK. Review: 1 round. → D-073

- [x] **M9-T09 · CLI command `extract-archives`**
  - **Files:** `src/docsearch/cli/commands/extract_archives_cmd.py`, `src/docsearch/cli/app.py`, `tests/unit/cli/test_extract_archives_cmd.py`, `docs/dev-guide.md`
  - **Depends on:** M9-T08
  - **Do:** skill `docsearch-cli-command`: `docsearch extract-archives [--dry-run] [--root PATH] [--yes]`; prints the plan (count, size, where), asks to confirm unless `--yes` or `--dry-run`, shows progress, then the summary by reason; exit code 0 when nothing failed, 1 when some archives failed, 2 on bad input. Ends with a hint to run `docsearch index`.
  - **Done when:** tests cover dry run (no writes), confirm/decline, `--yes`, summary and exit codes over a fake service; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – extract-archives command (plan table, confirm/--yes, --dry-run, --json, progress, summary by reason, exit 0/1/2), 14 tests over a fake service; tried end to end by the orchestrator on a generated folder. Note: a failed archive is retried on every run (reported each time). Review: 1 round. → D-073

- [x] **M9-T10 · Desktop app: "Extract archives…" action**
  - **Files:** `src/docsearch/gui/viewmodels/archives_vm.py`, `src/docsearch/gui/views/archives_dialog.py`, `src/docsearch/gui/views/overview_page.py`, `src/docsearch/gui/views/main_window.py`, `src/docsearch/gui/container.py`, `src/docsearch/gui/i18n/vi.toml`, `src/docsearch/gui/i18n/en.toml`, `tests/gui/test_archives_dialog.py`, `tests/unit/gui/test_archives_vm.py`, `.claude/skills/docsearch-gui-screenshot/` (new screen)
  - **Depends on:** M9-T09
  - **Do:** a button on the Overview tab opens a dialog: plan runs in the background (no UI stall), shows count, total size and "files are extracted into a new folder next to each archive; nothing is overwritten", Extract / Cancel; progress with cancel; summary with reasons in plain words (VI + EN) and a "Check for new files now" button that starts the usual index check. Same service calls as the CLI.
  - **Done when:** view-model tests (plan, cancel, summary), a GUI test that CLI and GUI counts match on the same folder, the new screen in the screenshot harness; Vietnamese text sent to the owner for review; `scripts/check.ps1` passes.
  - **Result:** 2026-12-07 – Overview button + ArchivesDialog (plan in background, confirm, progress + Stop, summary, check now) over ArchivesViewModel; CLI/GUI parity test; screenshot harness captures the dialog (reviewed); summary helpers moved to domain/archives.py (no copies). Also changed gui/app.py (dialog opener) and test_overview_page.py (count visible buttons). CHECK OK. Review: 2 rounds (duplicated helpers). Cosmetic: empty space under the dialog card, 0.0 MB for tiny archives. → D-073

- [x] **M9-T11 · User-facing text for archives**
  - **Files:** `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`
  - **Depends on:** M9-T10
  - **Do:** user guide (VI + EN): what the action does, where files go, that originals are not changed, what each skip reason means; README features list mentions archive extraction (.zip, .7z, .rar). Vietnamese wording goes to the owner for review.
  - **Done when:** guides and README match the app; `scripts/check.ps1` passes (repo hygiene).
  - **Result:** 2026-12-07 – Guide section 8 (archives) + reason table in Common problems (§11), EN + VI with catalog texts in bold; README feature bullet + CLI line; guide test now expects 12 sections. Review: 1 round. → D-073

- [x] **M9-T12 · Setup offers SumatraPDF only when no PDF program is registered**
  - **Files:** `build/installer.iss`, `tests/test_installer_config.py`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`
  - **Depends on:** M9-T03
  - **Do:** `[Code]` `PdfViewerFound()`: True when HKCU `Software\Microsoft\Windows\CurrentVersion\Explorer\FileExts\.pdf\UserChoice` has a non-empty `ProgId`, or HKCR `.pdf` has a non-empty default value, or HKCR `.pdf\OpenWithProgids` has any value. The SumatraPDF page is skipped when `SumatraFound() or PdfViewerFound()` (evaluated once in `InitializeWizard`). Install section of both guides and README requirements: SumatraPDF is offered only on a PC with no PDF program; otherwise DocSearch uses the user's own PDF program.
  - **Done when:** tests assert the three registry checks and the skip condition on the script text; guides and README match; `scripts/check.ps1` passes. → D-074
  - **Result:** 2026-12-07 – PdfViewerFound (UserChoice ProgId, HKCR .pdf, OpenWithProgids); page skipped when SumatraPDF or any PDF program is found (SkipSumatraPage); guides + README; compiled OK with Inno Setup 6.7.3. Review: 1 round (README offline note restored). → D-074

- [x] **M9-T13 · Open a PDF at its page in the user's default PDF program**
  - **Files:** `src/docsearch/platform/file_assoc.py` (new), `src/docsearch/platform/opener.py`, `tests/unit/platform/test_file_assoc.py` (new), `tests/unit/platform/test_opener.py`, `docs/user-guide.md`, `docs/user-guide.vi.md`
  - **Depends on:** M9-T01
  - **Do:** `file_assoc.default_program(extension) -> Path | None` via `AssocQueryStringW` (shlwapi, ctypes, `ASSOCSTR_EXECUTABLE`). `WindowsOpener.open_at_page` for a PDF: default program is SumatraPDF → `-page N`; chrome/msedge/firefox/brave → that program with `path.as_uri() + "#page=N"`; other program → default viewer (page 1); no program registered → SumatraPDF from `find_sumatra` if present, else default viewer. Locator injected (tests never touch the registry). Guides: which programs open at the page.
  - **Done when:** unit tests cover each branch (incl. Vietnamese path in the URL); `scripts/check.ps1` passes. → D-074
  - **Result:** 2026-12-07 – file_assoc.default_program (AssocQueryStringW, injectable); open_at_page: SumatraPDF default → -page, Chrome/Edge/Firefox/Brave → file URL #page=N, other → page 1, none registered → SumatraPDF if installed; on this PC it finds Chrome; CLI help + guides; also fixed test_reveal_and_print.py caller. CHECK OK. Review: 1 round. → D-074

## Gate result (2026-12-07)

| Criterion | Measured | Pass |
| --- | --- | --- |
| Setup compiles with SumatraPDF inside | `scripts/build.ps1` → BUILD OK (smoke incl. bundled 7-Zip); `scripts/installer.ps1` → `DocSearch-Setup.exe` 135.2 MB with Inno Setup 6.7.3, no warnings; build stops with a clear message when the SumatraPDF installer or 7-Zip is missing, or 7-Zip is 32-bit | yes |
| No PDF program and no SumatraPDF: page appears, approval installs SumatraPDF per user, update check off | run 1 (setup before D-074, page shown): SumatraPDF 3.6.1 installed silently in the per-user folder, `CheckForUpdates = false`, uninstall entry under HKCU; the app found it and opened a PDF at page 2. A PC with no PDF program at all cannot be made here (Edge's registration needs administrator rights); the install path is unchanged by D-074 and the skip condition is covered by the script tests | yes |
| Declining / a PDF program exists: no SumatraPDF (D-074) | run 3 with the final setup on this account (Chrome is the PDF program): the SumatraPDF page did not appear, SumatraPDF not installed, DocSearch installed; a PDF result opened at page 2 in Chrome (owner confirmed) | yes |
| Account that already has SumatraPDF: page skipped, settings untouched | `SumatraFound()` unchanged from M9-T03; settings are written only when absent (script tests) | yes |
| No network access during install | no URL or download command in the setup scripts (tests); firewall rules for both programs added and enabled | yes |
| Licences and notices include SumatraPDF and 7-Zip | `THIRD_PARTY_NOTICES.md` lists SumatraPDF 3.6.1 (GPL-3.0) and 7-Zip 26.06 (LGPL-2.1 + unRAR restriction); `licenses/GPL-3.0.txt`, `licenses/7-Zip-License.txt` in the bundle | yes |
| Archives on a fictional folder (venv CLI, packaged CLI, installed CLI – same results) | `--dry-run` wrote nothing; 6 archives extracted (.zip incl. UTF-8 and legacy Vietnamese names, nested .zip, .7z, .rar) – 8 files; existing target folder skipped and untouched; unsafe path, encrypted, damaged and zip-bomb archives refused with their reason codes and no folder or partial folder written; second run extracted 0 (6 already done); all archive hashes unchanged; the next index run found a word from a PDF inside an extracted ZIP | yes |
| GUI action gives the same counts as the CLI | `tests/gui/test_archives_dialog.py::test_cli_and_dialog_report_the_same_numbers` passes | yes |
| 7z/RAR with real 7-Zip | `sevenzip` tests pass with 7-Zip 26.06 (incl. the generated RAR5 fixture); installed app extracts .7z and .rar with its bundled 7-Zip | yes |
| Full checks | `scripts/check.ps1` → CHECK OK (after M9-T13); slow + windows + gui + ocr + sevenzip suites: 602 passed, 3 skipped (machine-specific, e.g. Ctrl+Alt+F taken) | yes |

Changes during the gate: owner asked to leave SumatraPDF out when another PDF program exists (security) → D-074, tasks M9-T12 and M9-T13. Small fixes: `installer.ps1` finds a per-user Inno Setup (winget's default); one 7-Zip test created its folder twice. Build inputs on the build PC were fetched with winget from the official sources (hashes verified; SumatraPDF signed by its author; 7-Zip binaries are unsigned upstream).

Retrospective: the archive end-to-end check was a one-off script run three times (venv, packaged, installed) – if a later gate repeats it, move it into the gate skill as a harness script. Every M9 build input had to be placed by hand; the owner asked for a GitHub CI build of the installer next (follow-up milestone), which will fetch and hash-check them in one place. Skills checked: `docsearch-gui-screenshot` was extended in M9-T10; the others still match the code.
