---
name: docsearch-milestone-gate
description: Verify a DocSearch milestone gate (M0–M7) – confirm all tasks done, run full checks and accuracy/performance measurements, write a gate report, and close the milestone in the plan.
---

<!-- Generated from .claude/skills/docsearch-milestone-gate/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Close a milestone gate

## Steps
1. **Tasks** – every task in the milestone file except the gate is `[x]` or dropped with a decision. If not, stop and list what remains.
2. **Full checks** – `scripts/check.ps1` plus slow suites relevant to the milestone: `pytest -m "slow"`; `-m ocr` (M3+); `-m windows` (M4+); `-m gui` (M5+); `-m real_data` when samples exist.
3. **Measure against the milestone gate** (milestone file header) and the targets table in requirements:
   - accuracy: run the harness → `reports/accuracy-<milestone>-<date>.md`
   - performance: peak memory, index time, search p95, where relevant
   - completeness: silent skips = 0
4. **Gate report** – append a "Gate result" section to the milestone file: date, each criterion with measured value and pass/fail, link to reports.
5. **If any criterion fails** – do not close. Add fix tasks (next free IDs) and report to the user.
6. **Close** – tick the gate task with **Result**; set milestone **Status: Done (YYYY-MM-DD)** in the milestone file, in the table in [docs/plan/README.md](../../../docs/plan/README.md) and in the milestone status table of [docs/roadmap.md](../../../docs/roadmap.md); refresh the short Status line of the public [README.md](../../../README.md) and [docs/features.md](../../../docs/features.md) for features/usage that now work; if the milestone added a visible feature or changed the main window, re-record `docs/img/gui/readme-demo.gif` and the `readme-*.png` (`docsearch-gui-screenshot`) and look at them; changelog entry; update targets/estimates in later milestones if measurements changed them (via `docsearch-record-change`).
7. **Retrospective (2–3 lines in the gate report)** – what repeated during this milestone? Which manual steps could be a harness script inside a skill? Create or extend those skills now (`docsearch-skill-authoring`), and check every existing skill still matches the code (stale commands, formats, paths).
