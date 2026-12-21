"""Resolve the launcher paths tied to the selected app data folder."""

from __future__ import annotations

import os
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Optional, Union

from pyapp.DONT_CHANGE import pyapp_settings as paths
from pyapp.DONT_CHANGE.scripts.standalone.file_tools import make_abs_path_relative_to_file
from pyapp.DONT_CHANGE.scripts.standalone.user_state import (
    PROMPT_MODES,
    StatePaths,
    data_storage,
    installed_directory,
    locations,
    seed_file,
)

DATA_MODE = "PYAPP_DATA_MODE"
DATA_DIR = "PYAPP_DATA_DIR"


def select_storage(
    s: Union[ModuleType, SimpleNamespace], *, interactive: bool = False, developer_file: str = paths.DEV_SETTINGS_PATH
) -> StatePaths:
    """Resolve the installed and portable paths and select one for this launch."""
    name = getattr(s, "program_name", "") or "PyApp"
    folder = installed_directory(name, getattr(s, "user_data_folder", ""))
    configured = getattr(s, "user_settings_path", "")
    files = None
    if configured:
        portable = Path(settings_file(configured, None, developer_file=developer_file))
        files = (portable, folder / portable.name)
    return data_storage(
        locations(
            getattr(s, "user_state_id", "") or name,
            getattr(s, "user_state_mode", "portable"),
            Path(paths.GENERATED_DIR),
            folder,
        ),
        interactive=interactive,
        settings_files=files,
        compare_profiles=bool(getattr(s, "user_state_id", "")),
    )


def installed_data(
    s: Union[ModuleType, SimpleNamespace], *, interactive: bool = False, developer_file: str = paths.DEV_SETTINGS_PATH
) -> Optional[Path]:
    """Get the installed data folder for this run, or None in portable mode."""
    if os.environ.get(DATA_MODE) == "portable":
        return None
    if os.environ.get(DATA_MODE) == "installed" and os.environ.get(DATA_DIR):
        return Path(os.environ[DATA_DIR])
    if getattr(s, "user_state_mode", "portable") == "portable":
        return None
    storage = select_storage(s, interactive=interactive, developer_file=developer_file)
    return None if storage.mode in ("portable", "prompt_portable") else storage.installed


def settings_file(configured: str, installed: Optional[Path], *, developer_file: str = paths.DEV_SETTINGS_PATH) -> str:
    """Resolve the editable user settings path."""
    if not configured:
        return ""
    portable = Path(make_abs_path_relative_to_file(configured, developer_file))
    return str(portable if installed is None else installed / portable.name)


def settings_defaults(portable: Path, developer_file: str = paths.DEV_SETTINGS_PATH) -> Path:
    """Return the shipped defaults or the legacy project settings file."""
    developer = Path(developer_file)
    defaults = developer.with_name("default_settings.py")
    return defaults if portable == developer.parent.parent / "settings.py" and defaults.is_file() else portable


def prepare_settings(
    s: Union[ModuleType, SimpleNamespace], installed: Optional[Path], *, developer_file: str = paths.DEV_SETTINGS_PATH
) -> str:
    """Create the editable settings file if it is missing, keeping any existing edits."""
    if not s.user_settings_path:
        return ""
    portable = Path(settings_file(s.user_settings_path, None, developer_file=developer_file))
    target = portable if installed is None else installed / portable.name
    if not target.exists():
        defaults = settings_defaults(portable, developer_file)
        if getattr(s, "user_state_mode", "") in PROMPT_MODES:
            other = (
                installed_directory(s.program_name, s.user_data_folder) / portable.name
                if installed is None
                else portable
            )
            if other.is_file():
                defaults = other
        if defaults.is_file():
            seed_file(target, defaults.read_bytes())
    return str(target)
