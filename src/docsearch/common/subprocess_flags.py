"""Flags for starting helper programs from the windowed app."""

import subprocess

NO_WINDOW: int = getattr(subprocess, "CREATE_NO_WINDOW", 0)
"""``CREATE_NO_WINDOW`` on Windows (a console program gets no window); 0 elsewhere."""
