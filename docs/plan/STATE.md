# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-06
- **Milestone:** M8 – UI refresh
- **Current task:** none
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M7 (tag M7-done, 2026-12-05)
- **Fix round:** 0 / 3
- **Base commit for current task:** 01118c9
- **Last good commit:** 01118c9
- **Last committed task:** M8-T12
- **Uncommitted work expected:** none
- **Progress file:** docs/plan/progress/M8-T12.md
- **Last check (`scripts/check.ps1`):** CHECK OK (M8-T12 close)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009
- **Next action:** next M8 task – dispatch implementer

## Recent history (last 5, newest first)

- 2026-12-06 – M8-T12 closed after 1 fix round (window width ≤ 1280 px, module split), CHECK OK.
- 2026-12-06 – M8-T17 closed: flaky tests root-caused (Qt pool leak) and guarded (D-069), CHECK OK.
- 2026-12-06 – M8-T11 closed: grouped search; small rename by orchestrator; flaky test_maintenance recurred → new task M8-T17.
- 2026-12-06 – M8-T16 closed: screenshots reviewed (light everywhere, check boxes visible, settings not clipped), CHECK OK.
- 2026-12-05 – M8-T08 closed (new skill docsearch-gui-screenshot); screenshot review found dark-mode/checkbox/settings-width defects → D-068, new task M8-T16.
