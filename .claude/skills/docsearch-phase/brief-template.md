# Task brief template (for Haiku)

Path: `docs/plan/briefs/<M>/<ID>.md`. Write for a capable but literal implementer with **no** context beyond this brief and the files it lists. Prefer exact over elegant. A good brief lets a reviewer check every line of the result.

```markdown
# <ID> · <Title>

**Milestone:** <M> · **Depends on:** <IDs> · **Plan:** docs/plan/<milestone file>#<anchor>

## Goal
1–3 sentences: what exists after this task and why it matters.

## Read first (only these)
- `path` – why (e.g. "signatures of FileRepository you must call")
- `docs/architecture.md` §N – which rule applies

## Preconditions (run; stop and report `blocked` if any fails)
- `command` → expected output
- (e.g. `.venv\Scripts\python -c "import docsearch.common.errors"` → no error)

## Files
<!-- The implementer records these in the progress file `## Files` manifest (only `A|M|D path` lines; never the progress file itself – the commit tool rejects it); progress notes go under a separate `## Notes` heading. -->
- Create: `path` – one-line purpose
- Modify: `path` – what changes
- Do not touch: anything else (especially plan/STATE/decisions/changelog)

## Steps
1. Concrete action. Include exact signatures, dataclass fields, SQL, config keys, constants.
   ```python
   def hash_file(path: Path, *, chunk_size: int = 1 << 20) -> str: ...
   ```
2. …
N. Write tests: list each test function name and what it asserts.

## Rules and pitfalls
- Layer rules that apply; helpers to reuse (with path); things Haiku tends to get wrong here.

## Verify (run all; all must pass)
- `.venv\Scripts\python -m pytest -q tests/test_bans.py tests/test_architecture.py tests/test_repo_hygiene.py` → pass (import and layer rules; seconds)
- `command` → expected result
- `.venv\Scripts\python .claude/skills/docsearch-phase/scripts/parallel_check.py` → `CHECK OK`

## Self-check (answer each with evidence in the report)
- [ ] Each "Done when" item from the plan, restated as a checkable fact
- [ ] Tests exist for: …
- [ ] No files outside the Files list changed
```

## Writing rules
- Restate every **Done when** from the plan as a self-check item; add the quality items (tests meaningful, layer rules).
- Give **signatures and data shapes**; leave function bodies to the implementer unless the logic is subtle (then give pseudocode).
- Give **expected outputs** for verification commands (exit code, counts, a key line).
- When a public signature changes, list its callers from the **whole repo** (`git grep -n <name>`): the scripts in `.claude/skills/` import product code too.
- A new migration changes the newest schema version: find every pinned number in the tests with `git grep -nE "(version|VERSION)[^=]*==? *<old>" -- tests` (also `tests/compat`, `tests/unit/jobs`) and extend the helpers that step an index back (`_back_to_version_*`). Name them all in the brief.
- Name **pitfalls** specific to the task (Windows paths, NFC/NFD, PyMuPDF quirks, transaction scope, memory).
- Keep it under ~250 lines; split the task if it needs more (add tasks with next free IDs and record the change).
- Windows commands use `.venv\Scripts\python -m ...` so they work in PowerShell and Bash.
