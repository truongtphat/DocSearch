# Developer guide

Keep this file current whenever tooling changes.

## Setup
Requires **Python 3.12** (64-bit) on Windows 10/11. The global `python` may be a newer version; always use the project venv.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -e ".[dev]"
```

The exact versions of the dev environment are recorded in `requirements-dev.lock`
(regenerate with `.venv\Scripts\python -m pip freeze --exclude-editable > requirements-dev.lock`).

## Everyday commands
| Command | What |
| --- | --- |
| `powershell -ExecutionPolicy Bypass -File scripts/check.ps1` | Ruff lint and format check, mypy strict, import contracts, tests (fast set). Prints `CHECK OK` on success; must pass before ticking a task |
| `bash scripts/check.sh` | Same checks from Git Bash |
| `.venv\Scripts\python -m pytest -m "not slow"` | Fast tests |
| `.venv\Scripts\python -m pytest -m slow` | Performance / large tests |
| `.venv\Scripts\python -m pytest -m real_data` | Tests on the owner's real samples (not in the repo) |
| `.venv\Scripts\python -m ruff format src tests` | Format code |

`check.ps1` stops at the first failing step and prints `CHECK FAILED at: <step>`.

## Public repo safety
The repo is public on GitHub; everything committed is visible forever. CLAUDE.md "Public repository" has the full rules. In short:
- No real documents, real file or folder names, real queries or OCR corrections, and no screenshots of real documents. Test data is synthetic. Tax codes in test data must fail the official checksum.
- No personal data: no emails (except placeholders and `noreply` addresses), no user-profile paths such as `C:\Users\<name>` (placeholders are fine), no staff names.
- No secrets: no tokens, keys, passwords or `.env` files.

**Real data lives outside the repo.** Owner samples are read from `DOCSEARCH_REAL_DATA` (a folder outside the repo). Reports from real data go to `reports/real/`, which is git-ignored. Tests that need real data use the `real_data` marker and skip when the variable is not set.

**The check.** `tests/test_repo_hygiene.py` scans every file git would publish (tracked, plus untracked files that are not ignored) and fails on: office or binary documents, files of 1 MB or more, email addresses, Windows user-profile paths, secrets, `.env`/key files, valid Vietnamese tax codes after `MST`, and real-data folders. Failure output shows the path, line and rule with the matched text masked. The check runs as part of `scripts/check.ps1`. Exceptions go in `tests/fixtures/hygiene_allowlist.txt` and need an entry in `docs/decisions.md`.

```powershell
.venv\Scripts\python -m pytest tests/test_repo_hygiene.py -q
powershell -ExecutionPolicy Bypass -File scripts/install-hooks.ps1   # once per clone
```

`install-hooks.ps1` sets `core.hooksPath` to `.githooks`. The pre-commit hook then runs the hygiene test before every commit.

**Commit email.** Set a GitHub no-reply address so your real email is not published in commits (placeholders only; use your own GitHub ID and login):
```powershell
git config user.email "<id>+<username>@users.noreply.github.com"
```

## Architecture checks
`import-linter` (run by `check.ps1` as the `imports` step, or directly with `.venv\Scripts\lint-imports`) enforces the layer rules from [architecture.md](architecture.md) §1. The contracts live in `[tool.importlinter]` in `pyproject.toml`:
- **Layered architecture** – `cli` and `gui` sit above `services`; `services` sits above the infrastructure packages; infrastructure sits above `text`/`config`, then `domain`, then `common`. Siblings separated by `|` may not import each other; siblings separated by `:` may, but the forbidden contracts below still apply.
- **Forbidden contracts** – `extractors`, `ocr`, `index`, and `accuracy` may not import the infrastructure packages they must stay independent of.

Reading a failure: `lint-imports` prints `Contracts: N kept, M broken`. Under **Broken contracts** it names the contract, then each offending import as `source -> target (l.<line>)`. Fix the import (move the shared helper down a layer, or pass the dependency in through the constructor); do not edit the contract to make it pass.

Bans on external libraries (network modules, `fitz`, `sqlite3`, and similar) are not import-linter contracts. They live in `tests/test_bans.py` (added in M0-T05), which runs as part of the pytest step.

## Troubleshooting
- Python 3.12 is required. If `py -3.12 --version` fails, install it with `winget install Python.Python.3.12`.
- Always run tools from `.venv`, not the global Python.

## Conventions
See [../CLAUDE.md](../CLAUDE.md) and [architecture.md](architecture.md).
