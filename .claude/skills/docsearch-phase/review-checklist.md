# Review checklist (Sonnet, after each implementer report)

Goal: catch "done for done". Verify facts yourself; the report is only a claim.

## 1. Run, don't read
- [ ] `py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py check <ID>` – git changes match the task manifest (no unexpected files, nothing missing); then compare the manifest with the brief's Files list. Unexpected files need a good reason. (Before M0-T13: `git status --short` against the manifest.)
- [ ] `.venv\Scripts\python .claude/skills/docsearch-phase/scripts/parallel_check.py` → `CHECK OK` (run it yourself, in the background, with no other tests running). Same steps as `scripts/check.ps1`, about 8 minutes.
- [ ] A failed part that is only a time limit on a busy PC may be run again with `--only "<part>"` on the same code; say so in STATE.
- [ ] The full check leaves slow tests out. A task that changes contract reading rules also needs `.venv\Scripts\python -m pytest -q tests/accuracy/test_contract_fields.py` (about 3 minutes), before or after the full check, not beside it.
- [ ] Run every **Verify** command from the brief; compare to the expected outputs.

## 2. Done-when, one by one
- [ ] For each plan **Done when** / brief self-check item: find the evidence (test name + assertion, command output). Missing evidence = not done.

## 3. Tests are real
- [ ] Read the new tests (`git diff <base> -- tests/`). Each asserts behaviour with concrete expected values; edge cases from the brief are present.
- [ ] No `assert True`, empty tests, broad `except`, `skip`/`xfail` added without reason, no existing test weakened or deleted.
- [ ] Spot-check one key test: would it fail if the core line were wrong? (Mentally mutate, or temporarily break the code and rerun that test, then restore.)

## 4. Code quality
- [ ] Right layer; no forbidden imports (import-linter + ban test pass, but also read the imports).
- [ ] No duplication of an existing helper; shared logic sits in `common/`, `text/` or `domain/`.
- [ ] Types precise (no needless `Any`), functions small, names clear, docstrings on public API.
- [ ] No hard-coded user paths, no global mutable state, dependencies injected.
- [ ] Errors typed (`DocSearchError` subclasses); nothing swallowed silently.
- [ ] Streams large data (generators); no full-list loads of files/pages.
- [ ] Offline, read-only originals, no document text in logs.
- [ ] No leftover debug prints, TODOs without a task ID, commented-out code.
- [ ] Touched modules left clean (CLAUDE.md "Leave touched code clean"): nothing only appended to a module already over ~300 lines or with mixed concerns. Any refactor keeps behaviour: public names still importable, existing tests unchanged and passing.

## 5. Public repo safety (repo is public on GitHub)
- [ ] `git status --short` shows no office files, databases, logs, `.env`, generated data or `reports/real/` content.
- [ ] Diff contains no emails, usernames, `C:\Users\<real name>` paths, tokens, real company/person data, real-looking tax codes; test data is fictional.
- [ ] `tests/test_repo_hygiene.py` passes (part of check.ps1 once M0-T12 is done).

## 6. Skills
- [ ] If the task touched something a skill or its scripts rely on (formats, commands, file layout), the skill was updated too.
- [ ] Any new skill script has tests, `--help`, documented exit codes, and is stdlib-only/offline (see `docsearch-skill-authoring`).

## 7. Docs
- [ ] dev-guide / architecture edits (if in brief) are accurate.
- [ ] If the task adds something users or visitors would notice (command, setup step, requirement, working feature), note it for the README update at close.

## Writing review items (when something fails)
Each item: `N. <file>:<line> – problem – expected – how to verify`. Concrete and minimal; no vague "improve quality". Order by importance. Put them in STATE.md before sending.

## Decide
- All pass → close the task (phase skill §2g).
- Problems → fix round (max 3).
- Brief was wrong (not the implementer) → fix the brief, record a decision if design changed, then send a fix round referencing the updated brief.
