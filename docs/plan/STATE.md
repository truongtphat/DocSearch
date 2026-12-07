# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-07
- **Milestone:** M9 – Installer prerequisites and archive extraction
- **Current task:** M9-T05
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M8 (tag M8-done, 2026-12-07)
- **Fix round:** 0 / 3
- **Base commit for current task:** df51328
- **Last good commit:** df51328
- **Last committed task:** M9-T11
- **Uncommitted work expected:** none
- **Progress file:** docs/plan/progress/M9-T11.md
- **Last check (`scripts/check.ps1`):** CHECK OK (after M9-T10)
- **Open review items:** gate: compile installer.iss; run sevenzip-marked tests with official 7-Zip (RAR5 fixture unverified)
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11)
- **Next action:** M9-T05 gate (docsearch-milestone-gate) – needs owner inputs: Inno Setup 6, SumatraPDF-install.exe, official 64-bit 7-Zip, a Windows account without SumatraPDF

## Recent history (last 5, newest first)

- 2026-12-07 – M9-T11 done (archive guide text); only the M9 gate remains
- 2026-12-07 – M9-T10 done after 1 fix round (archives dialog); CHECK OK
- 2026-12-07 – M9-T09 done (extract-archives CLI), tried end to end
- 2026-12-07 – M9-T08 done (archive service + table); CHECK OK
- 2026-12-07 – commit tool fixed (non-UTF-8 hook output crashed it and left a ledger entry); M9-T07 committed by hand per manual fallback
