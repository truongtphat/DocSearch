# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-16
- **Milestone:** M12 – Tool server for AI agents (MCP)
- **Current task:** none (next: M12-T09)
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M11 (tag M11-done, 2026-12-11)
- **Fix round:** none
- **Base commit for current task:** f6e382b
- **Last good commit:** f6e382b
- **Last committed task:** M12-T08
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** CHECK OK (M12-T08 review, 2026-12-16)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent texts ([agents] in vi.toml incl. the warnings and the short header "Dùng lần cuối", M12-T06) and a real MCP agent app on the owner's PC at the M12 gate (D-086); Vietnamese phrase-default text (user-guide.vi.md, Match list and OCR typos, M12-T14)
- **Next action:** brief M12-T09 (parity and speed), then dispatch

## Recent history (last 5, newest first)

- 2026-12-16 – 2026-12-16 – 2026-12-16 – M12-T08 leak/injection/read-only suites (review passed first round; mutation check: 3 planted leaks caught; no product leak; CHECK OK)
- 2026-12-16 – 2026-12-16 – 2026-12-16 – M12-T07 agent test corpora (review passed first round; OCR of the canary scan verified; CHECK OK)
- 2026-12-16 – 2026-12-16 – 2026-12-16 – M12-T06 AI agents settings + warning dialogs + badge (review passed first round; orchestrator fixed connect labels; CHECK OK); other session's work committed separately: 1f28fda README demo GIF, 3d41d59 app/installer icon (D-096)
- 2026-12-16 – 2026-12-16 – 2026-12-16 – M12-T05 AI agents view model (review passed first round; orchestrator added the follow-up read; CHECK OK; owner's D-095 README work committed separately as ea4271c)
- 2026-12-16 – 2026-12-16 – 2026-12-16 – M12-T04 docsearch mcp commands (review passed first round; orchestrator aligned the serve config exit to 3; CHECK OK; feat; D-094)
