# Execution state

> The single resume pointer. Owned by the Sonnet orchestrator (`docsearch-phase`); rewritten (not appended) at **every** stage change – before dispatching a subagent and after it returns.
> On resume: read this file, then verify it against `git status` / `git log` (git wins if they disagree). See skill `docsearch-resume`.

- **Updated:** 2026-12-15
- **Milestone:** M12 – Tool server for AI agents (MCP)
- **Current task:** none (next: M12-T04)
- **Stage:** ready
  <!-- one of: briefing | ready | implementing | reviewing | fixing | closing | gate | pushing | blocked | milestone-done -->
- **Last pushed:** M11 (tag M11-done, 2026-12-11)
- **Fix round:** none
- **Base commit for current task:** 2e8846f
- **Last good commit:** 2e8846f
- **Last committed task:** M12-T03
- **Uncommitted work expected:** none
- **Progress file:** none
- **Last check (`scripts/check.ps1`):** CHECK OK (M12-T03 review, 2026-12-15)
- **Open review items:** none
- **Waiting on owner:** 3 finance staff for the usability session (M5-T12); Inno Setup 6 to compile the installer + clean 8 GB Windows VM, offline, firewall-log review (M6 gate gap); SumatraPDF update-check setting; review of Vietnamese UI text; banner wording; more real golden queries and corrected pages (D-048); default OCR mode D-002; licence page wording D-009; Vietnamese install text in user-guide.vi.md §1 (M9-T04); Vietnamese archive dialog texts ([archives] in vi.toml, M9-T10); Vietnamese archive guide text (user-guide.vi.md §8, §11, M9-T11); Vietnamese install text after D-074 (user-guide.vi.md §1 items 2–3, M9-T12); Vietnamese open-at-page text (user-guide.vi.md §1 items 4, 6 and §5, M9-T13); Vietnamese log and resource texts (user-guide.vi.md §7, §11; [activity] resources_* in vi.toml, M10-T07); the log from the second PC (D-077); Vietnamese search-option texts ([advanced] in vi.toml, M11-T07; browse texts, M11-T13; Advanced panel texts, M11-T14); a folder of real e-invoice XML under DOCSEARCH_REAL_DATA and a spot check of 20 real invoices at the M13 gate (D-085); review of the Vietnamese AI-agent warning text (M12-T06) and a real MCP agent app on the owner's PC at the M12 gate (D-086)
- **Next action:** plan owner requests: versioning (bump per feature/fix) + app footer (author, GitHub link); then M12-T04

## Recent history (last 5, newest first)

- 2026-12-15 – 2026-12-15 – M12-T03 MCP stdio server (1 fix round: DB errors ended the server; CHECK OK; D-088 dual-era protocol)
- 2026-12-15 – 2026-12-15 – M12-T02 agent tools (review passed first round; orchestrator fixed a direct search import + unused param; CHECK OK; D-087 relative folder + indexed_folder number)
- 2026-12-15 – M12-T01 agent access model (review passed first round; CHECK OK). Follow-up: _write/_read helper duplicated in two services – candidate to move into index/
- 2026-12-15 – MCP tool server moved to the front as M12 with the owner (D-086): cloud warning, per-app approval, no document text by default; e-invoices → M13 (tasks renumbered, none started); later milestones +1
- 2026-12-11 – 2026-12-11 – M11-done CI build succeeded; M12 planned with the owner (D-085): e-invoice XML + Invoices view; PDF/scan fields → M13; roadmap +1
