# M9 – Installer prerequisites

**Goal:** the setup program checks what the PC is missing and, with the user's approval, installs it, fully offline. The app itself needs nothing from the PC (Python, Qt, the Visual C++ runtime, Tesseract and the language data are bundled), so the one optional extra is **SumatraPDF**, which opens a PDF at the matching page. The installer carries SumatraPDF's installer and offers to install it. It stops with a clear message on Windows older than 10. Owner request (D-072).
**Gate:** `DocSearch-Setup.exe` compiles with the SumatraPDF installer inside. On a Windows user account without SumatraPDF: the prerequisites page appears, approval installs SumatraPDF per user with its update check off, and DocSearch opens a PDF result at its page. Declining installs DocSearch without SumatraPDF (default viewer). On an account that already has SumatraPDF, the page does not appear and the existing SumatraPDF settings are not touched. No network access during install. Licence files and notices include SumatraPDF. `scripts/build.ps1` prints BUILD OK and `scripts/check.ps1` passes.
**Status:** Not started

## Design (D-072)

```
Welcome → Licence → Folder → Tasks → [Recommended extra: SumatraPDF] → Ready → Install → Finished
                                       shown only when SumatraPDF is not found
                                       ☑ Install SumatraPDF (opens PDFs at the matching page)
```

- **Found** = `SumatraPDF.exe` in `%LOCALAPPDATA%\SumatraPDF`, `%ProgramFiles%\SumatraPDF` or `%ProgramFiles(x86)%\SumatraPDF`, or the `InstallLocation` of the `SumatraPDF` uninstall key (HKCU, then HKLM). The app's `find_sumatra` checks the same folders, plus PATH.
- **Bundled file:** `SumatraPDF-install.exe` (64-bit installer, a build input like Tesseract; the build machine gets it once, see `docs/dev-guide.md`). It goes into the setup with `dontcopy` and is extracted to `{tmp}` only when the user approves, so it is never left in `{app}`.
- **Install:** `SumatraPDF-install.exe -install -s` (silent, current user, no administrator rights). Exit code checked; failure is reported on the Finished page and never fails the DocSearch install.
- **Privacy:** after a successful install, and only when `%LOCALAPPDATA%\SumatraPDF\SumatraPDF-settings.txt` does not exist yet, write it with `CheckForUpdates = false` (requirements, "Privacy"). An existing settings file is never changed.
- **Windows version:** `MinVersion=10.0` (Inno Setup's own message); 32-bit is already refused (`ArchitecturesAllowed=x64compatible`).

## Tasks

- [ ] **M9-T01 · The app finds a per-user SumatraPDF**
  - **Files:** `src/docsearch/platform/opener.py`, `tests/unit/platform/test_opener.py`
  - **Depends on:** M8-T10
  - **Do:** `find_sumatra` also checks `%LOCALAPPDATA%\SumatraPDF\SumatraPDF.exe` (after PATH, before Program Files; same injected `environ`). Docstring and module docstring updated.
  - **Done when:** tests cover PATH, LOCALAPPDATA, Program Files, Program Files (x86) and none found, with a fake `environ` and temporary folders; `scripts/check.ps1` passes.
  - **Result:**

- [ ] **M9-T02 · The build carries the SumatraPDF installer and its licence**
  - **Files:** `scripts/build.ps1`, `build/build_config.py`, `scripts/gen_notices.py`, `licenses/GPL-3.0.txt`, `THIRD_PARTY_NOTICES.md`, `tests/test_build_config.py` (covers `gen_notices.py` too), `docs/dev-guide.md`
  - **Depends on:** M9-T01
  - **Do:** `build.ps1` gets `-SumatraInstaller <file>` (default `%LOCALAPPDATA%\DocSearchDev\sumatra\SumatraPDF-install.exe`); the precondition step fails the build when it is missing; it is copied to `dist\prereq\SumatraPDF-install.exe` (outside `dist\DocSearch`, so it is not installed as part of the app) and a smoke check runs nothing from it (the file is only checked to exist and to be a PE executable). Its version comes from the file's version resource. `gen_notices.py` gains a SumatraPDF row (GPL-3.0, "installed separately with the user's approval, not modified") and copies `licenses/GPL-3.0.txt`; the bundle-contents check requires it. The dev guide says where the build machine gets the installer (64-bit, official site) and where to put it.
  - **Done when:** the build fails clearly without the installer and passes with it; notices list SumatraPDF with its version; tests pass; `scripts/check.ps1` passes.
  - **Result:**

- [ ] **M9-T03 · Installer: Windows check and the SumatraPDF approval page**
  - **Files:** `build/installer.iss`, `scripts/installer.ps1`, `tests/test_installer_config.py`
  - **Depends on:** M9-T02
  - **Do:** as in the design above: `MinVersion=10.0`; `[Files]` entry for `..\dist\prereq\SumatraPDF-install.exe` with `dontcopy`; `[Code]` `SumatraFound()` (folders + uninstall keys), a page from `CreateInputOptionPage` after the Tasks page, shown only when not found (`ShouldSkipPage`), one checkbox checked by default with a plain explanation; on `ssPostInstall`, when ticked, `ExtractTemporaryFile` + `Exec` with `-install -s`, then the settings file when absent; the Finished page notes a failed install. No URL, no download, no elevation for this step. `installer.ps1` fails clearly when `dist\prereq\SumatraPDF-install.exe` is missing.
  - **Done when:** tests assert each point above on the script text (per-user, silent flags, `dontcopy`, skip when found, settings only when absent, `CheckForUpdates = false`, failure note, no URL or network command, no `runas` for this step); `scripts/check.ps1` passes.
  - **Result:**

- [ ] **M9-T04 · User-facing text**
  - **Files:** `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`
  - **Depends on:** M9-T03
  - **Do:** the install section of the user guide (VI + EN) describes the new page and what declining means; README "Requirements" says the installer offers SumatraPDF. Vietnamese wording goes to the owner for review.
  - **Done when:** both guides and the README match the installer; `scripts/check.ps1` passes (repo hygiene).
  - **Result:**

- [ ] **M9-T05 · Gate: installer prerequisites**
  - **Files:** `docs/plan/M9-installer-prereqs.md`, `docs/plan/README.md`, `README.md`
  - **Depends on:** M9-T04
  - **Do:** build and compile (`scripts/build.ps1`, `scripts/installer.ps1`); run the setup on a Windows user account without SumatraPDF (approve, then a second run declining after uninstalling SumatraPDF) and on one that has it; record the results (aggregate only); run `docsearch-milestone-gate`.
  - **Done when:** every point of the gate above holds.
  - **Result:**
