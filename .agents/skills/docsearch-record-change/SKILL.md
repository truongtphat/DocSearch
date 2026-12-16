---
name: docsearch-record-change
description: Record a DocSearch decision or change – design choice, deviation from plan, requirement/scope change, experiment result – consistently across decisions.md, requirements, plan, architecture and changelog.
---

<!-- Generated from .claude/skills/docsearch-record-change/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Record a change or decision

Use whenever something is decided that is not already written down: a library or setting choice, a deviation from a task's Files/Do list, an experiment result (e.g. OCR DPI), a scope change from the owner, or a dropped/added task.

## Steps
1. **Decision entry** – append to [docs/decisions.md](../../../docs/decisions.md) using the template, next free `D-NNN`, today's date, status `Accepted` (or `Proposed` if the owner must confirm). Include numbers when the decision came from a measurement.
2. **Superseding** – if it replaces an earlier decision, set the old one's status to `Superseded by D-NNN` (do not rewrite its text).
3. **Ripple updates** – edit every affected document in the same change:
   - Requirement or scope → [requirements/DocSearch.md](../../../requirements/DocSearch.md) (keep its style: short, plain).
   - Tasks → milestone file: add tasks (next free ID), mark dropped ones `- [x] ~~…~~ _(dropped → D-NNN)_`, adjust **Do/Done when**. Never renumber.
   - Design → [docs/architecture.md](../../../docs/architecture.md).
   - Owner inputs → "Inputs needed" list in [docs/plan/README.md](../../../docs/plan/README.md).
4. **Reference** – put `→ D-NNN` in the related task's **Result** line.
5. **Changelog** – mention the decision in the current task's changelog entry.
6. **Tell the user** – one line: what was decided and which docs changed. If status is `Proposed`, ask them to confirm.

## Harness tool (use instead of one-off edit scripts)
`py -3 .claude/skills/docsearch-record-change/scripts/doc_tool.py decision --file ENTRY.md` appends a decision (the heading `## D-NNN · Title` must carry the next free number) and `... changelog --file ENTRY.md` adds a changelog entry above the newest one (heading `## YYYY-MM-DD · Title`). Write `ENTRY.md` with the Write tool (UTF-8), never through a shell here-document. The tool reads and writes UTF-8, keeps the file's line endings, replaces the file atomically and refuses to write a result shorter than the original. Exit 1 means nothing was written. Reason: a hand-written edit script once emptied `docs/decisions.md` (console encoding error mid-write).
