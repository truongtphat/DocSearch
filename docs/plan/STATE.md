# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-07
- **Milestone:** M9 – Installer prerequisites and archive extraction
- **Current task:** M9-T05
- **Stage:** gate
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M8 (tag M8-done, 2026-12-07)
- **Fix round:** 0 / 3
- **Base commit for current task:** 75b09b9
- **Last good commit:** 75b09b9
- **Last committed task:** M9-T13
- **Uncommitted work expected:** none
- **Progress file:** docs/plan/progress/M9-T13.md
- **Last check (`scripts/check.ps1`):** CHECK OK (after M9-T13)
- **Open review items:** gate paused for D-074 (owner: skip SumatraPDF when a PDF program exists); gate so far: build OK, installer compiled, sevenzip tests pass, archive checks pass (venv + packaged CLI), setup run 1 (approve) passed
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 23, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13)
- **Next action:** rebuild + compile setup, run setup on this PC (page must not appear), confirm Chrome opens at page, finish gate

## Recent history (last 5, newest first)

- 2026-12-07 – M9-T13 done (PDF opens at page in default PDF program); gate resumed
- 2026-12-07 – M9-T12 done (setup skips SumatraPDF when a PDF program exists)
- 2026-12-07 – Owner asked to skip SumatraPDF when another PDF program exists (security) → D-074, tasks M9-T12/T13 added; gate paused
- 2026-12-07 – Owner inputs installed (Inno Setup 6.7.3 per-user, 7-Zip 26.06, SumatraPDF 3.6.1 installer); sevenzip tests pass (fixed a duplicate mkdir in one test); M9 gate started
- 2026-12-07 – M9 gate blocked: Inno Setup, SumatraPDF installer and 64-bit 7-Zip not on this PC
