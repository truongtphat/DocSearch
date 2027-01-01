# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2027-01-01
- **Milestone:** M15 – Contract and invoice fields
- **Current task:** none
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M14 (tag M14-done, 2026-12-23)
- **Fix round:** 0
- **Base commit for current task:** 6035231
- **Last good commit:** 6035231
- **Last committed task:** M15-T47
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** 2027-01-01, M15-T47: CHECK OK: 15200 tests, 1104 s; accuracy file 35 passed; real contracts 135 of 140, all sure right
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14); Vietnamese MCP part of user-guide.vi.md §12 (M12-T10); Vietnamese shortcut and keyboard texts (user-guide.vi.md §11; settings.hotkey* in vi.toml, M14-T12); Vietnamese plain-word texts (copy table in docs/plan/briefs/M14/M14-T19.md, M14-T19); Vietnamese contracts and PDF invoice text (user-guide.vi.md §8, M15-T17); Vietnamese reasons of contract fields (contracts.reason_* in vi.toml: confirm_payment, several_payments, unsure_payment, passage_next_page, words_digits, several_terms, M15-T47)
- **Next action:** M15-T49 (fresh unseen contracts by an agent that has not read the rules), then M15-T50; M15-T45 (invoices) is open too. Write the brief first

## Recent history (last 5, newest first)

- 2027-01-01 – M15-T47 closed: value, payment sentence and period read; unseen contracts 6 of 9 sure payment terms wrong, so payment terms are always to check → D-132; new tasks M15-T49, T50
- 2026-12-29 – M15-T48 closed: full check 1,542 s to 632 s on a quiet PC, no test dropped; M15-T47 goes on
- 2026-12-29 – M15-T44 closed: header and parties of realistic contracts, no wrong sure value there → D-131
- 2026-12-28 – M15-T46 closed: 18 realistic tuning contracts and 3 look-alikes
- 2026-12-28 – M15-T43 closed: realistic unseen contracts; recall 0.476, sure 89 of 114 right → D-130; new task M15-T46 before T44
