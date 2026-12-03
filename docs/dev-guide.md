# Developer guide

_Filled in by M0-T01; keep it current whenever tooling changes._

## Setup
- Python 3.12 (64-bit), Windows 10/11.
- `uv sync --all-groups` (or `python -m venv .venv` + `pip install -e .[dev]`).

## Everyday commands
| Command | What |
| --- | --- |
| `scripts/check.ps1` | Lint, format check, mypy, import contracts, network ban, fast tests – must pass before ticking a task |
| `pytest -m "not slow"` | Fast tests |
| `pytest -m slow` | Performance / large tests |
| `pytest -m real_data` | Tests on owner's real samples (not in repo) |

## Conventions
See [../CLAUDE.md](../CLAUDE.md) and [architecture.md](architecture.md).
