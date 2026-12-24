# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-25
- **Milestone:** M15 – Contract and invoice fields
- **Current task:** M15-T32
- **Stage:** closing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M14 (tag M14-done, 2026-12-23)
- **Fix round:** 1
- **Base commit for current task:** df3cec0
- **Last good commit:** df3cec0
- **Last committed task:** M15-T32
- **Uncommitted work expected:** M15-T32 files, its brief and progress file, the plan and this file
- **Progress file:** docs/plan/progress/M15-T32.md
- **Last check (`scripts/check.ps1`):** CHECK OK: 13548 tests, 5465s (M15-T32, 2026-12-25)
- **Open review items:** none
- **Waiting on owner:** contract check sheet reports/real/contract-check.xlsx, 15 real contracts (M15-T16); 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19)
- **Next action:** full check of M15-T32 running; if OK tick and commit; then brief M15-T30 (wider rules, measured once on the fresh held-out set)

## Recent history (last 5, newest first)

- 2026-12-25 – 2026-12-25 – M15-T32 closed: realistic tuning invoices; 1 fix round plus orchestrator fixes (table lines, title and wrapped-name truth); CHECK OK: 13548 tests, 5465s. Slip: an orchestrator grep printed about 10 code lines of the unseen layouts (labels of the amount in words); not used, to be named beside the measurement after M15-T30
- 2026-12-25 – 2026-12-25 – M15-T31 closed: fresh unseen invoice layouts, not opened by the orchestrator; no fix round; CHECK OK: 13433 tests, 1653s
- 2026-12-25 – 2026-12-25 – M15-T29 closed: checks on read invoices, links for late scans; no fix round; CHECK OK: 13406 tests, 1345s
- 2026-12-25 – 2026-12-25 – M15-T28 closed: one invoice list over XML and PDF, nothing counted twice; 1 fix round; CHECK OK: 13353 tests, 1126s
- 2026-12-24 – M15-T27 closed: invoices without XML are read by the background pass; no fix round, small fixes by the orchestrator; list split off to M15-T28
