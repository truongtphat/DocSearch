# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-05
- **Milestone:** M8 – UI refresh
- **Current task:** M8-T01
- **Stage:** implementing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M7 (tag M7-done, 2026-12-05)
- **Fix round:** 0 / 3
- **Base commit for current task:** 7106dea
- **Last good commit:** d290e89
- **Last committed task:** M7-T02
- **Uncommitted work expected:** none
- **Progress file:** docs/plan/progress/M8-T01.md
- **Last check (`scripts/check.ps1`):** CHECK OK (M5 gate; gui/windows/ocr/slow suites pass)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; Match box 'Include OCR typos' entry; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009
- **Next action:** wait for implementer M8-T01, then review

## Recent history (last 5, newest first)

- 2026-12-05 – Owner request: user guide for staff (VI + EN) as M8-T15; README/plan roadmap rows updated, M8 In progress.
- 2026-12-05 – Owner request: Word files previewed with original layout via cached Word PDF (D-067); tasks M8-T13, M8-T14 added with briefs.
- 2026-12-05 – Owner request: results grouped by file (D-066); tasks M8-T11 (service + CLI) and M8-T12 (GUI list) added with briefs.
- 2026-12-05 – M8 briefs written (T01–T10).
- 2026-12-05 – M8 UI refresh planned (D-064, D-065); roadmap M8–M16 renumbered to M9–M17.
