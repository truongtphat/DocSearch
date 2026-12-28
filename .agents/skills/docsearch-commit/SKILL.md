---
name: docsearch-commit
description: Commit a finished DocSearch task from its recorded file manifest, or push a finished milestone after automatic safety checks – one command each, no repo scanning. Use at task close and after a passed milestone gate.
---

<!-- Generated from .claude/skills/docsearch-commit/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Commit a task / push a milestone

Principle: **know what changed by recording it, not by searching for it.** Files are recorded while the work happens; this skill verifies the record against git in one step and commits exactly those files.

Harness tool: `.claude/skills/docsearch-commit/scripts/commit_tool.py` (built in M0-T13). Run with `py -3` (stdlib only).

## Inputs the workflow keeps up to date
- **Task manifest** – section `## Files` in `docs/plan/progress/<ID>.md`: one line per path, `A path` (added), `M path` (modified), `D path` (deleted). The implementer appends as it works; the orchestrator appends files it changes itself (`commit_tool.py add-files <ID> <paths…>`).
- **Orchestrator docs** – changes under `docs/`, `requirements/`, `README.md`, `CLAUDE.md`, `.claude/skills/`, `.claude/agents/` are always allowed in a task commit (the orchestrator updates the plan, STATE, changelog, decisions, architecture, README, skills).
- **Milestone ledger** – `docs/plan/changes/<M>.md`, committed: one entry per task (`<ID> · <title>` + file list). Written by `commit_tool.py task`.

## Commit a task (at the end of `docsearch-phase` §2g)
```
py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task <ID> [--type <type>] [--summary "<imperative text>"]
```
`--type` defaults to `feat`; pick the one that fits the task (see [Commit messages](#commit-messages)). `--summary` defaults to the task title with a lower-case first letter; pass one when the title is not an imperative phrase or is too long.

What it does, in order, stopping at the first failure:
1. Reads the manifest and the task title from the milestone file.
2. Runs `git status --porcelain` **once**; every changed path must be in the manifest or the orchestrator-doc paths. Anything else → `FAIL unexpected: <paths>` (nothing staged).
3. Manifest paths that show no change → `WARN listed-but-unchanged` (not fatal; reported).
4. Appends the task entry to `docs/plan/changes/<M>.md`; sets STATE `Last committed task: <ID>`.
5. `git add -- <exact paths>` (never `git add -A`), then `git commit` with message `<type>(<ID>): <summary>`, a blank line, the task's **Result** text (date removed, wrapped at 72) as the body, a blank line and the attribution line from `.claude/skills/docsearch-commit/references/attribution.txt`. The pre-commit hook runs the repo hygiene scan; if it fails, the commit is aborted and the tool prints the hook output.
6. Prints `OK <sha> <n> files` and deletes the progress file.

Exit codes: `0` committed · `1` check failed, unknown type or subject over 72 characters (read the message, fix, re-run) · `2` nothing to commit.
Dry run for review: `commit_tool.py check <ID>` runs steps 1–3 only.

**Version (D-091):** `--bump` (default `auto`: feat → minor, fix → patch, other types → none) raises the app version in the same commit; see [references/versioning.md](references/versioning.md).

## Push a milestone (`docsearch-phase` §3 [gate-and-push](../docsearch-phase/gate-and-push.md), after the gate commit)
```
py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py push <M>
```
Checks, all inside the tool, then pushes:
1. Branch is `main`; working tree clean.
2. Every task in `docs/plan/changes/<M>.md` – including the gate task – has its `<type>(<ID>): …` commit on `main` (tasks pushed earlier in the milestone count; legacy `<ID>: …` subjects still count), and every non-dropped task of the milestone file is in the ledger.
3. `git fetch origin`; local is ahead only (behind/diverged → `FAIL` – never rebase, merge or force).
4. Outgoing files contain no office documents, databases, logs, generated or real data.
5. Every outgoing author email is on `users.noreply.github.com` (prints domains only).
6. The milestone status table in `docs/roadmap.md` matches `docs/plan/README.md`.
7. Tag `<M>-done` does not exist yet.
8. Creates the tag, `git push origin main`, `git push origin <M>-done`. Never `--force`.

Prints a PASS/FAIL line per check and a final summary (tasks, commits, files, tag). Exit `0` pushed · `1` a check failed (nothing pushed) · `3` push failed (network/auth – everything stays committed; retry later). `--dry-run` runs checks 1–7 only.

Run `scripts/check.ps1` before `push` (the gate already did; re-run only if anything changed since).

## On failure
- `unexpected` files: if they belong to the task, `add-files` them and re-run; if not (user edits, stray output), stop and ask the user – never commit or delete them.
- `git add failed: pathspec` after a `git mv`: `git reset -q` (index only, files stay), re-run.
- Hygiene hook failure: fix the content (never bypass the hook), re-run.
- Push check failure: set STATE `blocked: <check> – <message>` and tell the user.

## Manual fallback
Only if the tool itself is broken: same rules by hand (read the manifest, one `git status --porcelain`, `git add -- <paths>`, commit `<type>(<ID>): <summary>` + body + attribution, append the ledger entry). Never `git add -A`, never force.

## Very first commit
If the planning files (CLAUDE.md, docs/, .claude/, README.md, requirements/) are not committed yet, commit them first as `docs(plan): add project plan and workflow` before M0-T01's commit.

## Commit messages
`<type>(<scope>): <imperative summary>` ≤ 72 chars, body wrapped at 72 (what and why), then trailers (D-089). Types, scopes and examples: [references/commit-messages.md](references/commit-messages.md) – read it before any commit made by hand.
