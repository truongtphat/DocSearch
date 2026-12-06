# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-06
- **Milestone:** M8 – UI refresh
- **Current task:** M8-T15
- **Stage:** blocked
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M7 (tag M7-done, 2026-12-05)
- **Fix round:** 0 / 3
- **Base commit for current task:** 852e329
- **Last good commit:** 852e329
- **Last committed task:** M8-T15
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** CHECK OK (M8-T15 review)
- **Open review items:** none
- **Waiting on owner:** review of the Vietnamese wording of docs/user-guide.vi.md (M8-T15, blocks the M8 gate); 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009
- **Next action:** after owner approves the guide wording (or sends corrections): tick M8-T15, then run gate M8-T10

## Recent history (last 5, newest first)

- 2026-12-06 – M8-T15 built after 1 fix round (Help shown in-app, D-070), CHECK OK, committed; blocked on owner wording review.
- 2026-12-06 – M8-T09 closed: docs and README match M8; 2 small README fixes by orchestrator.
- 2026-12-06 – M8-T14 closed after 1 fix round (preview.py split); gui_shots cleanup flake fixed by orchestrator, CHECK OK.
- 2026-12-06 – M8-T14 review: behaviour OK, real-Word test passes; fix round 1 for preview.py size; orchestrator fixed gui_shots cleanup flake
- 2026-12-06 – M8-T13 closed: Word PDF + preview cache; small race fix by orchestrator, CHECK OK.
