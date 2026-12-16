---
name: docsearch-skill-authoring
description: Create or update a DocSearch project skill, including its harness scripts and their tests – use when a kind of work repeats, a procedure is error-prone, or code/docs a skill depends on have changed.
---

<!-- Generated from .claude/skills/docsearch-skill-authoring/SKILL.md by .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py. Do not edit: change the source and run the script. -->
# Create or maintain a skill

Policy: [CLAUDE.md](../../../CLAUDE.md) "Skill policy" (D-012). Skills hold repeatable procedures; **deterministic steps are scripts inside the skill**, not prose.

## When
- Second time the same kind of work happens and no skill covers it.
- A step is easy to get wrong by hand (parsing plan files, editing STATE.md, git safety checks, generating fixtures).
- Code, formats, commands or docs referenced by an existing skill changed → update that skill in the same change.

## Layout
```
.claude/skills/<name>/          # name: docsearch-<kebab-case>, equal to the frontmatter name
  SKILL.md                      # frontmatter: name, description (one sentence: what + when); optional model
  scripts/<unique_name>.py      # harness tools
  tests/test_<unique_name>.py   # one test file per script
  references/*.md               # optional long templates/checklists, linked from SKILL.md
```

## Writing SKILL.md
- Start with when to use it, then numbered steps.
- For each script step: the exact command (`py -3 .claude/skills/<name>/scripts/<tool>.py <args>`), what success looks like, and what to do on each failure exit code.
- Link every file you mention with a relative link; keep it short (move long material to `references/`).

## Token budget (D-090)
Descriptions load in every session; SKILL.md and agent files on every use. `skill_lint.py` fails the build above the limits.
- Description ≤ 300 characters: what + when, no detail.
- SKILL.md and `.claude/agents/*.md` ≤ 6 KB. Keep only the path run every time; move once-per-milestone steps, templates, tables and examples to linked files (`references/*.md` or beside SKILL.md) read on demand.
- Don't restate CLAUDE.md or another skill – link to it.
- A script beats prose: a deterministic step written as a script costs one command instead of paragraphs of instructions.
- Script output: one line per result (`PASS`/`FAIL`/`OK …`), details only on failure; never dump files.

## Writing a harness script
- `argparse` CLI with `--help`; subcommands for related actions; `--root` option (default: repo root) so tests can point at a temp folder.
- Exit codes: `0` success, `1` check failed / invalid input, `2` nothing to do or waiting (document any others in SKILL.md).
- Stdlib only, offline, deterministic. If it truly needs project packages, say "requires venv" in SKILL.md and run it with `.venv\Scripts\python`.
- Read/write text as UTF-8 with `\n` line endings; preserve everything it does not intend to change.
- Never print document text, emails, or personal paths; mask if unavoidable.
- Fully typed (mypy strict clean), ruff clean, small functions; pure functions for logic, thin `main()` for I/O.
- File names unique across all skills (pytest/mypy treat them as top-level modules).

## Tests
- `tests/test_<tool>.py` imports the script by adding `../scripts` to `sys.path`.
- Build inputs in `tmp_path` (fake plan files, temp git repos); cover success, each failure exit code, and that unrelated content is preserved byte-for-byte.
- Run: `.venv\Scripts\python -m pytest .claude/skills/<name> -q`, then `scripts/check.ps1`.

## Register and record
1. Add the skill to the table in CLAUDE.md "Repeated work → skills".
2. If other skills should call it, update them to use the script instead of manual steps.
3. Changelog entry; decision entry if it changes how the workflow runs.
4. Commit with the task that needed it (or as `chore(skills): <imperative summary>` if standalone).

## Antigravity mirror (D-099)
After any change under `.claude/skills`, `.claude/agents` or to `CLAUDE.md`: `py -3 .claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py` (rewrites `.agents/` and `AGENTS.md`; `check` exits 1 while stale). Scripts and tests are not copied. A new agent tool or model needs a row in its `TOOL_MAP`/`MODEL_MAP` (exit 1 names it).

## Maintaining
- While working, not only at gates: when a skill misled you, missed a step, or made you read more than needed, fix it in the same change.
- When a script's output format or commands change, update SKILL.md and every skill that calls it.
- Remove dead skills (and their table row) rather than leaving them stale.
