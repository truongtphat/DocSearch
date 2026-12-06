# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-07
- **Milestone:** M8 – UI refresh
- **Current task:** M8-T18
- **Stage:** closing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M7 (tag M7-done, 2026-12-05)
- **Fix round:** 0 / 3
- **Base commit for current task:** 95edf96
- **Last good commit:** 95edf96
- **Last committed task:** M8-T18
- **Uncommitted work expected:** none
- **Progress file:** docs/plan/progress/M8-T18.md
- **Last check (`scripts/check.ps1`):** CHECK OK (M8-T18/T19/T20 together)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009
- **Next action:** commit M8-T18, M8-T19, M8-T20 (stash the others' files for each commit), then finish gate M8-T10

## Recent history (last 5, newest first)

- 2026-12-07 – M8-T18/T19/T20 reviewed, CHECK OK; slow suites pass (scenario B 1.6 ms stall, OCR memory 12/12).
- 2026-12-06 – M8 gate: checks x3 OK, screens/timing/parity pass; slow suites 2 failures → fix tasks M8-T18 (OCR double re-queue race) and M8-T19 (scenario B timeout).
- 2026-12-06 – M8-T15 ticked: owner approved the Vietnamese guide wording.
- 2026-12-06 – M8-T15 built after 1 fix round (Help shown in-app, D-070), CHECK OK, committed; blocked on owner wording review.
- 2026-12-06 – M8-T09 closed: docs and README match M8; 2 small README fixes by orchestrator.
