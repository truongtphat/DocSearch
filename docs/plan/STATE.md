# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-22
- **Milestone:** M14 – Office-first UI refresh
- **Current task:** none (next: M14-T16)
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M12 (tag M12-done, 2026-12-16)
- **Fix round:** 0
- **Base commit for current task:** e329803
- **Last good commit:** e329803
- **Last committed task:** M14-T15
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** all steps OK (M14-T15, 2026-12-22, parallel shards)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); confirm two proposed drops of D-103 (Group by file switch, Start/Details footer buttons); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12)
- **Next action:** write the brief for M14-T16 (Settings sections; memory and processor lines move to the IT section) and dispatch it; retake the user-guide Overview, Activity and Log pictures and README images before the M14 gate

## Recent history (last 5, newest first)

- 2026-12-22 – 2026-12-22 – M14-T15 Overview problems, history and log; Activity tab removed (one fix round; all checks OK in parallel shards)
- 2026-12-22 – 2026-12-22 – M14-T14 Overview summary, folders and scanned pages (one fix round; all checks OK in parallel shards)
- 2026-12-22 – 2026-12-22 – M14-T13 Invoices tab restyle (no fix round; all checks OK in parallel shards)
- 2026-12-22 – 2026-12-22 – M14-T12 keyboard loop and global shortcut (fix rounds 2 + tool-button frames; all checks OK in parallel shards; flaky test_worker_crash_log noted)
- 2026-12-21 – 2026-12-21 – M14-T11 preview toolbar and two-colour highlights (fix rounds 3: width, height, clipping; CHECK OK)
