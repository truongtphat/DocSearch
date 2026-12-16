---
name: docsearch-task
description: Implement one DocSearch plan task end to end – pick it, build it in the right layer with tests, run checks, tick it done and update docs. Use for any task ID like M2-T03 or "do the next task".
---

<!-- Generated from .claude/skills/docsearch-task/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Implement a DocSearch plan task

> **Single-session fallback.** The normal flow is `docsearch-phase` (Sonnet orchestrates, the Haiku `docsearch-implementer` subagent codes, Sonnet reviews). Use this skill only when the user asks one agent to do a task alone. Even then: keep `docs/plan/STATE.md` updated at every step, follow the task's brief in `docs/plan/briefs/<M>/<ID>.md` if one exists, and review your own work with `.claude/skills/docsearch-phase/review-checklist.md` before ticking.

## 1. Pick
- If no ID was given: `rg "^- \[ \] \*\*M" docs/plan` and take the lowest-numbered open task in the earliest unfinished milestone whose **Depends on** tasks are all `[x]`. Skip `_(blocked…)_` tasks.
- Read: the task, its milestone header, [CLAUDE.md](../../../CLAUDE.md), relevant sections of [docs/architecture.md](../../../docs/architecture.md), and [docs/decisions.md](../../../docs/decisions.md).
- Append ` _(in progress)_` to the task line.

## 2. Design check (before coding)
- Which layer/package owns this? Follow the **Files** list; if you need a different location, it must respect the dependency rule – record a decision if it deviates.
- Is there an existing helper in `common/`, `text/`, `domain/` you should reuse? Never duplicate; move shared code down a layer.
- Is this a plugin (file type, OCR engine, preprocess step, CLI command)? Use the matching skill: `docsearch-extractor`, `docsearch-cli-command`.

## 3. Build
- Types everywhere, small functions, constructor-injected dependencies, frozen dataclasses for data.
- Tests in the same change: unit tests next to the layer's test folder; fixtures via `docsearch_testkit` (skill `docsearch-test-data`).
- No network imports, no writes to user files, no document text in logs.

## 4. Verify
- Run `scripts/check.ps1` (or `scripts/check.sh` from Bash). Fix until green.
- Check each **Done when** criterion explicitly; if one cannot be met, do not tick – mark `_(blocked: …)_` and explain.

## 5. Close
- Change `- [ ]` to `- [x]`, remove `_(in progress)_`, fill **Result:** `YYYY-MM-DD – what was built; key files; deviations → D-NNN`.
- Add a changelog entry at the top of [docs/changelog.md](../../../docs/changelog.md).
- If design/schema/interfaces/process changed → update [docs/architecture.md](../../../docs/architecture.md).
- If you chose something not dictated by the plan → `docsearch-record-change`.
- If new work was discovered → add a task with the next free ID at the end of the right milestone.
- If this was the last task before the gate, say so; the gate uses `docsearch-milestone-gate`.
- If you repeated a kind of work no skill covers, create a skill (see CLAUDE.md "Repeated work → skills").

## 6. Report
Tell the user: task ID, what was built, test results, docs updated, next task.
