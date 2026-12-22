"""The editable copy of the settings window (M5-T08): the values, their setters and the candidate.

``SettingsViewModel`` adds validation, saving and the index actions on top. No Qt.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from docsearch.config.settings import Settings
from docsearch.domain.enums import OcrMode
from docsearch.gui.viewmodels.source_folders import SourceFolders


class SettingsEdits:
    """The values the window edits, copied from the saved ``Settings``."""

    def __init__(self, base: Settings) -> None:
        self._base = base
        self._hotkey = base.hotkey
        self._theme = base.theme
        self._folders = SourceFolders(base.roots)
        self._excluded: list[str] = list(base.excluded_folders)
        self._ocr_mode = OcrMode(base.ocr_mode)
        self._dpi = base.ocr_dpi
        self._workers = base.workers
        self._language = base.ui_language
        self._notifications = base.notifications
        self._startup_check = base.startup_check
        self._watch_folders = base.watch_folders
        self._nightly_enabled = base.nightly_enabled
        self._nightly_time = base.nightly_time
        self._auto_pause = base.auto_pause
        self._auto_pause_cpu = base.auto_pause_cpu_percent

    # --- the editable values ---------------------------------------------------------------
    @property
    def roots(self) -> tuple[Path, ...]:
        """The folders to search, as edited."""
        return self._folders.folders

    @property
    def excluded_folders(self) -> tuple[str, ...]:
        """Folder names the indexer skips, as edited."""
        return tuple(self._excluded)

    @property
    def ocr_mode(self) -> OcrMode:
        """The scanned-page mode, as edited."""
        return self._ocr_mode

    @property
    def dpi(self) -> int:
        """The scan reading resolution, as edited."""
        return self._dpi

    @property
    def workers(self) -> int:
        """Files read at the same time, as edited."""
        return self._workers

    @property
    def ui_language(self) -> str:
        """The language code chosen for the window texts."""
        return self._language

    @property
    def notifications(self) -> bool:
        """Whether desktop notifications are wanted."""
        return self._notifications

    @property
    def hotkey(self) -> str:
        """The global shortcut as typed or chosen; empty means none (M14-T12)."""
        return self._hotkey

    @property
    def theme(self) -> str:
        """The colour theme as chosen: ``system``, ``light`` or ``dark`` (M14-T16)."""
        return self._theme

    def set_theme(self, value: str) -> None:
        """Choose the colour theme; ``apply`` saves it and the window switches at once."""
        self._theme = value

    def set_hotkey(self, text: str) -> None:
        """Set the shortcut text; ``validate`` reports text that is not a usable shortcut."""
        self._hotkey = text.strip()

    @property
    def startup_check(self) -> bool:
        """Whether the indexer checks for new and changed files when it starts (M6-T01)."""
        return self._startup_check

    @property
    def watch_folders(self) -> bool:
        """Whether the indexer watches the folders for changes (M6-T02)."""
        return self._watch_folders

    @property
    def nightly_enabled(self) -> bool:
        """Whether the nightly check runs (M6-T03); registered when the settings are applied."""
        return self._nightly_enabled

    @property
    def nightly_time(self) -> str:
        """The time of the nightly check as typed, ``HH:MM``."""
        return self._nightly_time

    @property
    def auto_pause(self) -> bool:
        """Whether the OCR workers pause on battery or a busy CPU (M6-T04)."""
        return self._auto_pause

    @property
    def auto_pause_cpu(self) -> int:
        """The CPU share (percent) above which the workers pause, as edited."""
        return self._auto_pause_cpu

    def set_auto_pause(self, enabled: bool) -> None:
        """Turn auto-pause on or off; it applies the next time the indexer starts."""
        self._auto_pause = enabled

    def set_auto_pause_cpu(self, value: int) -> None:
        """Set the CPU limit; ``validate`` checks the range."""
        self._auto_pause_cpu = value

    def set_nightly_enabled(self, enabled: bool) -> None:
        """Turn the nightly check on or off (applied by ``apply``)."""
        self._nightly_enabled = enabled

    def set_nightly_time(self, text: str) -> None:
        """Set the nightly time as typed; ``validate`` checks the format."""
        self._nightly_time = text.strip()

    def set_ocr_mode(self, mode: OcrMode) -> None:
        """Choose the scanned-page mode."""
        self._ocr_mode = OcrMode(mode)

    def set_dpi(self, value: int) -> None:
        """Set the reading resolution; ``validate`` reports values out of range."""
        self._dpi = value

    def set_workers(self, value: int) -> None:
        """Set the number of files read at the same time; ``validate`` checks the range."""
        self._workers = value

    def set_ui_language(self, code: str) -> None:
        """Choose the language of the window texts (applied by ``apply``)."""
        self._language = code

    def set_notifications(self, enabled: bool) -> None:
        """Turn desktop notifications on or off (read by the notifier, M5-T09)."""
        self._notifications = enabled

    def set_startup_check(self, enabled: bool) -> None:
        """Turn the start-up check on or off; it applies the next time the indexer starts."""
        self._startup_check = enabled

    def set_watch_folders(self, enabled: bool) -> None:
        """Turn the folder watcher on or off; it applies the next time the indexer starts."""
        self._watch_folders = enabled

    def add_root(self, path: Path) -> str | None:
        """Add a folder to search; returns the catalog key of a refusal, or ``None``."""
        return self._folders.add(path)

    def remove_root(self, path: Path) -> None:
        """Remove a folder from the list to search."""
        self._folders.remove(path)

    def add_excluded(self, name: str) -> bool:
        """Add a folder name to skip; False when the name is empty or already listed."""
        clean = name.strip()
        if not clean or clean in self._excluded:
            return False
        self._excluded.append(clean)
        return True

    def remove_excluded(self, name: str) -> None:
        """Remove a folder name from the skip list."""
        self._excluded = [item for item in self._excluded if item != name]

    def _store(self, new: Settings) -> None:
        self._base = new

    def _candidate(self) -> Settings:
        return replace(
            self._base,
            roots=self._folders.folders,
            excluded_folders=tuple(self._excluded),
            ocr_mode=self._ocr_mode,
            ocr_dpi=self._dpi,
            workers=self._workers,
            ui_language=self._language,
            notifications=self._notifications,
            startup_check=self._startup_check,
            watch_folders=self._watch_folders,
            nightly_enabled=self._nightly_enabled,
            nightly_time=self._nightly_time,
            auto_pause=self._auto_pause,
            auto_pause_cpu_percent=self._auto_pause_cpu,
            hotkey=self._hotkey,
            theme=self._theme,
        )

    def _known_roots(self) -> tuple[Path, ...]:
        """Saved and edited folders: the index work must not touch either set."""
        return tuple(dict.fromkeys((*self._base.roots, *self._folders.folders)))
