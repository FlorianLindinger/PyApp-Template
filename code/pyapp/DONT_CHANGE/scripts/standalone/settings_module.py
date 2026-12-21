"""Route 'import settings' to the selected external file without changing sys.path."""

from __future__ import annotations

import importlib.util
import os
import sys
from importlib.machinery import ModuleSpec, SourceFileLoader
from pathlib import Path
from types import CodeType
from typing import TYPE_CHECKING, List, Optional, Sequence, TypeVar

if TYPE_CHECKING:
    from typing_extensions import override
else:
    _Method = TypeVar("_Method")

    def override(method: _Method) -> _Method:
        return method


def use_settings_file(path: Path, *, spawn_workers: bool = False) -> None:
    """Load this Python file when the app or its spawned workers import settings."""
    if path.suffix.lower() == ".py" and path.is_file():
        if spawn_workers:
            _use_for_spawn(path.absolute())
        else:
            sys.meta_path.insert(0, _SettingsFinder(path))


def _use_for_spawn(path: Path) -> None:
    """Set up the import before multiprocessing re-runs main in a fresh interpreter."""
    from multiprocessing import spawn

    sys.meta_path.insert(0, _SettingsFinder(path))
    original = spawn.get_command_line
    loader = os.fsencode(__file__).hex()
    settings = os.fsencode(path).hex()
    # Windows multiprocessing quotes the whole -c argument. Hex paths avoid embedded quotes.
    bootstrap = (
        "import os, runpy; from pathlib import Path; "
        f"runpy.run_path(os.fsdecode(bytes.fromhex('{loader}')))['_use_for_spawn']("
        f"Path(os.fsdecode(bytes.fromhex('{settings}')))); "
    )

    def get_command_line(**kwargs: object) -> List[str]:
        command = original(**kwargs)
        if command[-3:-2] != ["-c"] or command[-1] != "--multiprocessing-fork" or not isinstance(command[-2], str):
            raise RuntimeError("The multiprocessing worker command cannot load the selected settings file.")
        command[-2] = bootstrap + command[-2]
        return command

    spawn.get_command_line = get_command_line


class _SettingsFinder:
    def __init__(self, path: Path) -> None:
        self.path = path

    def find_spec(
        self, fullname: str, _path: Optional[Sequence[str]], _target: object = None, /
    ) -> Optional[ModuleSpec]:
        if fullname == "settings":
            path = str(self.path)
            return importlib.util.spec_from_file_location(fullname, path, loader=_SettingsLoader(fullname, path))
        return None


class _SettingsLoader(SourceFileLoader):
    @override
    def get_code(self, fullname: str) -> CodeType:
        # Editable settings may change twice within the same timestamp tick of Python's bytecode cache.
        path = self.get_filename(fullname)
        return self.source_to_code(self.get_data(path), path)
