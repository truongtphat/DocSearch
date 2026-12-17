# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-17
- **Milestone:** M13 – E-invoice data and the Invoices view
- **Current task:** M13-T08
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M12 (tag M12-done, 2026-12-16)
- **Fix round:** 0
- **Base commit for current task:** 9eeb89b
- **Last good commit:** 276a7a4
- **Last committed task:** M13-T07
- **Uncommitted work expected:** none
- **Progress file:** –
- **Last check (`scripts/check.ps1`):** CHECK OK (M13-T25, 2026-12-17; the full run passed apart from two hygiene tests tripped by two unrelated untracked local files, now excluded locally)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); confirm the three proposed drops of D-103 (Group by file switch, Start/Details footer buttons, Overview charts) before M14-T06/T08/T14
- **Next action:** M13-T07 … T18; then the log viewer M13-T19–T24 (D-101); M13-T25 done (out of order, owner asked); then M14 office-first UI refresh (D-103, briefs not written yet)

## Recent history (last 5, newest first)

- 2026-12-17 – 2026-12-17 – M13-T07 link e-invoices to PDFs (review passed first round; CHECK OK)
- 2026-12-17 – 2026-12-17 – M13-T25 no console window for helper programs (out of order, owner asked; review passed first round) → D-102
- 2026-12-16 – M13-T06 index e-invoices (1 fix round: survey counts XML; reviewer pinned 28/4 split)
- 2026-12-16 – check.ps1 hung once in pytest (~2 h, child processes would not stop); rerun with faulthandler_timeout passed in 7 min – watch for an intermittent subprocess hang
- 2026-12-16 – M13-T04 invoice checks + number words (review passed first round) → D-098
