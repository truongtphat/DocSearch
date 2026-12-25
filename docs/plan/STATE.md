# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-25
- **Milestone:** M15 – Contract and invoice fields
- **Current task:** none
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M14 (tag M14-done, 2026-12-23)
- **Fix round:** 0
- **Base commit for current task:** 54e0d47
- **Last good commit:** 54e0d47
- **Last committed task:** M15-T17
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** CHECK OK: 14168 tests, 1697s (M15-T17, 2026-12-25); after it only guide, requirements and plan texts changed, their tests run again: OK
- **Open review items:** none
- **Waiting on owner:** contract check sheet reports/real/contract-check.xlsx, 15 real contracts (M15-T16); 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19); Vietnamese contracts and PDF invoice text (user-guide.vi.md §8, M15-T17)
- **Next action:** brief M15-T38 (party names without the representative), then implement; M15-T16 waits for the owner's checked contract sheet

## Recent history (last 5, newest first)

- 2026-12-25 – M15-T17 closed: guides, README and pictures for contracts and PDF invoices; no fix round, the text on totals corrected by the reviewer; new task M15-T38
- 2026-12-25 – M15-T37 closed: the stop test of the scan readers no longer depends on how busy the PC is; no product change
- 2026-12-25 – M15-T15 closed: contracts and PDF invoices for AI agents → D-123; no fix round, small clean-ups by the reviewer; the stop time of a scan reader missed its limit once → new task M15-T37
- 2026-12-25 – M15-T36 closed: PDF invoices in the app → D-122; two fix rounds; one speed test missed its limit once under load, passed alone 4 times and in the final full check; CHECK OK: 14079 tests, 1452s
- 2026-12-25 – M15-T34 closed: view model for PDF invoices in the app, screen unchanged; one fix round; CHECK OK: 13965 tests, 1036s
