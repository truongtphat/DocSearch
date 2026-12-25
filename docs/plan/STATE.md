# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-25
- **Milestone:** M15 – Contract and invoice fields
- **Current task:** none (next: M15-T34)
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M14 (tag M14-done, 2026-12-23)
- **Fix round:** 0
- **Base commit for current task:** bf9623a
- **Last good commit:** bf9623a
- **Last committed task:** M15-T14
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** 13904 tests, 1111s: all parts OK but one time limit in test_worker_orphans (busy PC); that part run again alone on the same code: OK, 34 tests (M15-T14, 2026-12-25)
- **Open review items:** none
- **Waiting on owner:** contract check sheet reports/real/contract-check.xlsx, 15 real contracts (M15-T16); 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19)
- **Next action:** M15-T34 (app view model): split the app task as the contracts were (view model, then screen M15-T36), commit the brief, dispatch

## Recent history (last 5, newest first)

- 2026-12-25 – 2026-12-25 – M15-T14 closed (v0.74.0): PDF invoices in the command line, JSON and export → D-121; one fix round; 13904 tests, one time-limit part run again alone: OK
- 2026-12-25 – 2026-12-25 – M15-T35 closed: 3 realistic gate invoices, one fix round (too close to existing layouts); gate set not measured; CHECK OK: 13795 tests, 1144s
- 2026-12-25 – 2026-12-25 – M15-T33 closed: complete truth for unseen and gate invoices; unseen text recall 0.909, scans 0.78, no wrong sure value; owner agreed to replace 3 unreal gate invoices (M15-T35); CHECK OK: 13785 tests, 1110s
- 2026-12-25 – 2026-12-25 – M15-T30 closed (v0.72.0): wider invoice rules, tuning targets met, 1 fix round. Unseen layouts measured once: all recognised, text recall 0.914, scans 0.80, gate target not reached there → D-120, M15-T33
- 2026-12-25 – 2026-12-25 – M15-T32 closed: realistic tuning invoices; 1 fix round plus orchestrator fixes (table lines, title and wrapped-name truth); CHECK OK: 13548 tests, 5465s. Slip: an orchestrator grep printed about 10 code lines of the unseen layouts (labels of the amount in words); not used, to be named beside the measurement after M15-T30
