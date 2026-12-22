"""Screenshot matrix: one gui_shots run for each language, display scale and theme (M14-T20).

Needs the project venv (each run uses it)::

    .venv\\Scripts\\python .claude/skills/docsearch-gui-screenshot/scripts/shot_matrix.py ^
        --out reports/screens/T20 --langs vi,en

Each combination is one process of ``gui_shots.py``; at most three run at a time, and all of them
write into the same ``--out`` folder. The combinations are every language x 100, 125 and 150 %
x light and dark. The window sizes are logical pixels: 100 % 1366x768, 125 % 1536x864 and
150 % 1280x720 (each one is a 1920x1080 laptop at that scale). Output: one line per run (``OK`` or
``FAIL``), the output of the failed runs only, and a summary. Exit codes: 0 every run wrote its
pictures, 1 a run failed, 2 bad arguments. ``--dry-run`` prints the combinations and runs nothing.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from shot_base import DEFAULT_OUT, EXIT_FAIL, EXIT_OK, LANGUAGES, SCALES

GUI_SHOTS = Path(__file__).resolve().with_name("gui_shots.py")
MAX_PARALLEL = 3
DEFAULT_LANGS = ("vi",)
SIZES: dict[int, tuple[int, int]] = {100: (1366, 768), 125: (1536, 864), 150: (1280, 720)}

Runner = Callable[[Sequence[str]], subprocess.CompletedProcess[str]]


@dataclass(frozen=True)
class Run:
    """One combination: a language, a display scale in percent and a theme."""

    lang: str
    scale: int
    dark: bool

    @property
    def label(self) -> str:
        """``vi-125-dark``: the language, the scale and the theme of the run."""
        return f"{self.lang}-{self.scale}-{'dark' if self.dark else 'light'}"

    @property
    def size(self) -> tuple[int, int]:
        """The window size of this scale, in logical pixels."""
        return SIZES[self.scale]


def build_runs(langs: Sequence[str]) -> tuple[Run, ...]:
    """Every combination of the languages, the scales and the two themes, in a stable order."""
    return tuple(
        Run(lang, scale, dark) for lang in langs for scale in SCALES for dark in (False, True)
    )


def run_args(run: Run, out: Path) -> list[str]:
    """The arguments of ``gui_shots.py`` for one combination (the script path comes first)."""
    width, height = run.size
    args = [
        str(GUI_SHOTS),
        "--out",
        str(out),
        "--lang",
        run.lang,
        "--scale",
        str(run.scale),
        "--size",
        f"{width}x{height}",
    ]
    if run.dark:
        args.append("--dark")
    return args


def _default_runner(args: Sequence[str]) -> subprocess.CompletedProcess[str]:
    """Run ``gui_shots.py`` with the interpreter of this process; its output is captured."""
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, check=False)


def _print_failure(run: Run, done: subprocess.CompletedProcess[str]) -> None:
    print(f"FAIL {run.label} exit {done.returncode}")
    sys.stdout.write(done.stdout)
    sys.stderr.write(done.stderr)


def run_matrix(
    runs: Sequence[Run],
    out: Path,
    runner: Runner = _default_runner,
    parallel: int = MAX_PARALLEL,
) -> int:
    """Run every combination, ``parallel`` at a time; returns 0 when all runs succeed, else 1."""
    out.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with ThreadPoolExecutor(max_workers=parallel) as pool:
        results = list(pool.map(lambda run: runner(run_args(run, out)), runs))
    failed = 0
    for run, done in zip(runs, results, strict=True):
        if done.returncode == 0:
            print(f"OK {run.label}")
        else:
            failed += 1
            _print_failure(run, done)
    elapsed = time.monotonic() - started
    print(f"{len(runs) - failed} of {len(runs)} runs ok in {elapsed:.0f} s")
    return EXIT_OK if failed == 0 else EXIT_FAIL


def _langs(text: str) -> tuple[str, ...]:
    """Parse ``vi,en``; an unknown or empty language is an argparse error."""
    langs = tuple(part.strip() for part in text.split(",") if part.strip())
    unknown = [lang for lang in langs if lang not in LANGUAGES]
    if not langs or unknown:
        raise argparse.ArgumentTypeError(
            f"--langs takes {' and '.join(LANGUAGES)} separated by commas, got {text!r}"
        )
    return langs


def build_parser() -> argparse.ArgumentParser:
    """The command line of the matrix."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help="output folder for PNGs")
    parser.add_argument(
        "--langs", type=_langs, default=DEFAULT_LANGS, help="languages, e.g. vi,en (default vi)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="print the combinations and run nothing"
    )
    return parser


def main(argv: Sequence[str] | None = None, runner: Runner = _default_runner) -> int:
    """Run the matrix (or print it with ``--dry-run``); returns the process exit code."""
    args = build_parser().parse_args(argv)
    runs = build_runs(args.langs)
    if args.dry_run:
        for run in runs:
            width, height = run.size
            print(f"{run.label} {width}x{height}")
        return EXIT_OK
    return run_matrix(runs, args.out.resolve(), runner)


if __name__ == "__main__":
    sys.exit(main())
