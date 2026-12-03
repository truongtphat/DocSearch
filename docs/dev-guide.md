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

## Troubleshooting
- Python 3.12 is required. If `py -3.12 --version` fails, install it with `winget install Python.Python.3.12`.
- Always run tools from `.venv`, not the global Python.

## Conventions
See [../CLAUDE.md](../CLAUDE.md) and [architecture.md](architecture.md).
