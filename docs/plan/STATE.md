# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-28
- **Milestone:** M15 – Contract and invoice fields
- **Current task:** M15-T16
- **Stage:** reviewing
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M14 (tag M14-done, 2026-12-23)
- **Fix round:** 0
- **Base commit for current task:** 7adc1fe
- **Last good commit:** 7adc1fe
- **Last committed task:** M15-T41
- **Uncommitted work expected:** M15-T16 files
- **Progress file:** docs/plan/progress/M15-T16.md
- **Last check (`scripts/check.ps1`):** 2026-12-28, M15-T41: CHECK OK: 14330 tests
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19); Vietnamese contracts and PDF invoice text (user-guide.vi.md §8, M15-T17)
- **Next action:** contract list p95 0.30-0.35 s misses 0.2 s (party filter): find the fix, plan it as its own task

## Recent history (last 5, newest first)

- 2026-12-28 – M15-T41 closed: a role in brackets that wraps is read; all slow accuracy tests pass; no fix round
- 2026-12-28 – M15-T40 closed: damaged contract scans, 57 of 62 values right (24 before), sure values 91 of 91 → D-128; no fix round, eight defects fixed in review
- 2026-12-28 – M15-T39 closed: Word 60 of 60 and 83 of 83 sure values right on the real contracts → D-127; one fix round; new task M15-T41 (slow test failing since T38)
- 2026-12-27 – owner confirmed the contract sheet; first real measurement: sure precision 0.969, recall 0.521 → new tasks M15-T39 (Word labels) and M15-T40 (scans)
- 2026-12-27 – owner confirmed the M23 plan → D-125; M15-T16 still waits for the contract sheet (nothing marked yet)
