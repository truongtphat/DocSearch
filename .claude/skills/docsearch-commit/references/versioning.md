# Versioning (D-091)

The app version goes up with every finished feature or fix. It is kept in three places that must always agree:

| File | Line |
| --- | --- |
| `pyproject.toml` | `version = "X.Y.Z"` in the `[project]` table only |
| `src/docsearch/__init__.py` | `__version__ = "X.Y.Z"` |
| `build/installer.iss` | `#define MyAppVersion "X.Y.Z"` |

## Rules
- Semantic versions. While below 1.0: a task committed as `feat` raises the minor number (0.1.0 → 0.2.0); a `fix` raises the patch number (0.2.0 → 0.2.1). `docs`, `test`, `refactor`, `chore` and the other types do not change it.
- `commit_tool.py task` does the bump inside the task commit: the three files, the ledger heading (`## <ID> · <title> (v0.2.0)`), the commit body (last paragraph `Version 0.1.0 → 0.2.0.`) and the task's changelog heading (` · v0.2.0` appended). A failed commit restores all of them.
- `--bump major|minor|patch|none` overrides the type rule for one task.
- 1.0.0 is set by hand, with `--bump major`, for the first installer the owner releases to staff.

## Examples
```
py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task M12-T13 --type feat
    → VERSION 0.1.0 -> 0.2.0 … OK <sha> <n> files
py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task M12-T14 --type fix --summary "fix x"
    → VERSION 0.2.0 -> 0.2.1 …
py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task M12-T15 --type docs
    → no VERSION line; the version files are not touched
py -3 .claude/skills/docsearch-commit/scripts/commit_tool.py task M13-T01 --type chore --bump major
    → VERSION 0.x.y -> 1.0.0 (first staff release, by hand)
```

## Manual use
`scripts/version_tool.py` (stdlib only, runs before the venv exists):
```
py -3 .claude/skills/docsearch-commit/scripts/version_tool.py show
py -3 .claude/skills/docsearch-commit/scripts/version_tool.py check
py -3 .claude/skills/docsearch-commit/scripts/version_tool.py bump minor --dry-run
py -3 .claude/skills/docsearch-commit/scripts/version_tool.py bump minor
```
- `show` prints the version. `check` prints `OK version X.Y.Z` (exit 0), or `FAIL` and one line per file (exit 1) when the places differ or are not `X.Y.Z`.
- `bump` prints `old -> new`; `--dry-run` writes nothing. Exit 1 on a failed check or a missing or ambiguous version line, 2 on a usage error.
- Files are read and written as bytes, so line endings (CRLF in `.iss` or `pyproject.toml`) and all other bytes stay as they were.

The test `tests/test_version_sync.py` fails the build when the three places disagree in the real repository.
