"""Dev tool update-launcher: replace code/pyapp/DONT_CHANGE with a newer PyApp-Template release.

It first shows what changes (versions, changelog, new and removed settings, files) and asks. The
folder is swapped by scripts/standalone/launcher_swap.py, started from the temporary folder once
this tool's window has closed, because that window's batch file is inside DONT_CHANGE. The
previous version stays in generated/launcher_backups.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path
from typing import Dict, List, NamedTuple, Set

from pyapp.DONT_CHANGE import pyapp_settings as paths
from pyapp.DONT_CHANGE.scripts.console_tools import print_fields, print_heading, print_info, print_success
from pyapp.DONT_CHANGE.scripts.dev_tools.common import confirm
from pyapp.DONT_CHANGE.scripts.errors import SetupError
from pyapp.DONT_CHANGE.scripts.github.update_check import fetch_latest, version_key

# Inside generated/ (ignored by Git) and on the same drive as DONT_CHANGE, so the swap only renames.
UPDATE_DIR = Path(paths.GENERATED_DIR) / "launcher_update"
BACKUP_DIR = Path(paths.GENERATED_DIR) / "launcher_backups"
# Local caches and build output, never part of a release.
NOT_RELEASED = {"tmp", "__pycache__", ".ruff_cache", ".pytest_cache"}
DOWNLOAD_TIMEOUT_SECONDS = 60
SHOWN = 15


class Changes(NamedTuple):
    added: List[str]
    removed: List[str]
    changed: List[str]


def cmd_update_launcher(arguments: List[str]) -> None:
    """Update the launcher (DONT_CHANGE) to the newest release; shows the changes and asks first."""
    parser = argparse.ArgumentParser(prog="update-launcher", description=cmd_update_launcher.__doc__)
    parser.add_argument("--zip", help="a downloaded release .zip instead of the newest GitHub release")
    parser.add_argument("--allow-major", action="store_true", help="also update to a new major version")
    parser.add_argument("--check", action="store_true", help="only show what would change")
    options = parser.parse_args(arguments)
    print_heading("Update the launcher")
    shutil.rmtree(UPDATE_DIR, ignore_errors=True)
    UPDATE_DIR.mkdir(parents=True)
    archive = Path(options.zip) if options.zip else _download_latest(UPDATE_DIR / "release.zip")
    launcher = launcher_folder(extract(archive, UPDATE_DIR / "extracted"))
    current, new = paths.LAUNCHER_VERSION, launcher_version(launcher)
    print_fields([("Installed", current), ("New", new), ("Source", archive)])
    problem = update_problem(current, new, options.allow_major)
    if problem:
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        print_info(problem)
        return
    _show_changes(Path(paths.DONT_CHANGE_DIR), launcher, current)
    if options.check or not confirm(f"\nReplace DONT_CHANGE {current} with {new}?"):
        shutil.rmtree(UPDATE_DIR, ignore_errors=True)
        print_info("Nothing was changed.")
        return
    _start_swap(launcher, current)


def launcher_version(launcher: Path) -> str:
    """LAUNCHER_VERSION of the launcher folder `launcher`, read without importing it."""
    text = (launcher / "pyapp_settings.py").read_text(encoding="utf-8")
    match = re.search(r'(?m)^LAUNCHER_VERSION = "([^"]+)"', text)
    if not match:
        raise SetupError(f"{launcher}: no LAUNCHER_VERSION in pyapp_settings.py.")
    return match.group(1)


def update_problem(current: str, new: str, allow_major: bool) -> str:
    """Why `new` must not replace `current`; "" when the update may go ahead."""
    if not version_key(new):
        return f"{new!r} is not a version number; nothing was changed."
    if version_key(new) <= version_key(current):
        return f"The launcher is up to date ({current}); nothing was changed."
    if version_key(new)[0] > (version_key(current) or (0,))[0] and not allow_major:
        return (
            f"{new} is a new major version: it may need extra steps (see its CHANGELOG.md). "
            "Read them, then run update-launcher --allow-major."
        )
    return ""


def extract(archive: Path, target: Path) -> Path:
    """Unpack `archive` into `target`, refusing members that would land outside it."""
    try:
        with zipfile.ZipFile(archive) as bundle:
            for name in bundle.namelist():
                parts = Path(name).parts
                if Path(name).is_absolute() or ".." in parts or (parts and ":" in parts[0]):
                    raise SetupError(f"Unsafe path in {archive.name}: {name}")
            bundle.extractall(target)
    except (OSError, zipfile.BadZipFile) as error:
        raise SetupError(f"Cannot read {archive}: {error}") from error
    return target


def launcher_folder(root: Path) -> Path:
    """The DONT_CHANGE folder in an unpacked release or repository archive."""
    found = sorted(path.parent for path in root.glob("**/DONT_CHANGE/pyapp_settings.py"))
    if not found:
        raise SetupError("The archive has no DONT_CHANGE folder with pyapp_settings.py.")
    return min(found, key=lambda path: len(path.parts))


def file_changes(old: Path, new: Path) -> Changes:
    """Files added, removed and changed from `old` to `new`, as relative paths."""
    before, after = _file_hashes(old), _file_hashes(new)
    return Changes(
        added=sorted(set(after) - set(before)),
        removed=sorted(set(before) - set(after)),
        changed=sorted(name for name in set(before) & set(after) if before[name] != after[name]),
    )


def setting_names(defaults: Path) -> Set[str]:
    """The settings a dev_settings_default.py defines: its top-level assignments."""
    try:
        tree = ast.parse(defaults.read_text(encoding="utf-8"))
    except (OSError, SyntaxError):
        return set()
    names: Set[str] = set()
    for node in tree.body:
        targets = (
            node.targets if isinstance(node, ast.Assign) else [node.target] if isinstance(node, ast.AnnAssign) else []
        )
        names.update(target.id for target in targets if isinstance(target, ast.Name))
    return names


def changelog_since(changelog: Path, current: str) -> List[str]:
    """The lines of the CHANGELOG.md sections for versions newer than `current`."""
    try:
        lines = changelog.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    shown: List[str] = []
    keep = False
    for line in lines:
        heading = re.match(r"^## (\S+)", line)
        if heading:
            keep = version_key(heading.group(1)) > version_key(current)
        if keep:
            shown.append(line)
    return shown


# --- Private helpers ---


def _download_latest(target: Path) -> Path:
    latest = fetch_latest(paths.TEMPLATE_REPOSITORY)
    if not latest or not latest.get("zip"):
        raise SetupError(
            f"Cannot find the newest release of {paths.TEMPLATE_REPOSITORY} (offline?). "
            "Download its .zip yourself and run update-launcher --zip PATH."
        )
    print_info(f"Downloading {latest['version']} from {latest['zip']} ...")
    # The release address GitHub's API returned for the template's fixed repository.
    request = urllib.request.Request(latest["zip"], headers={"User-Agent": "PyApp-Template-update"})  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=DOWNLOAD_TIMEOUT_SECONDS) as response:  # noqa: S310
            target.write_bytes(response.read())
    except OSError as error:
        raise SetupError(f"The download failed: {error}") from error
    return target


def _file_hashes(folder: Path) -> Dict[str, str]:
    hashes: Dict[str, str] = {}
    for path in folder.rglob("*"):
        relative = path.relative_to(folder)
        if path.is_file() and not NOT_RELEASED.intersection(relative.parts):
            hashes[relative.as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _show_changes(old: Path, new: Path, current: str) -> None:
    notes = changelog_since(new / "CHANGELOG.md", current)
    if notes:
        print_heading("What changed (CHANGELOG.md)")
        print("\n".join(notes[:40]))
        if len(notes) > 40:
            print_info(f"... {len(notes) - 40} more lines in {new / 'CHANGELOG.md'}")
    before = setting_names(old / "data" / "dev_settings_default.py")
    after = setting_names(new / "data" / "dev_settings_default.py")
    print_heading("Developer settings")
    print_fields(
        [
            ("New", ", ".join(sorted(after - before)) or "none (they use their defaults until you add them)"),
            ("Removed", ", ".join(sorted(before - after)) or "none"),
        ]
    )
    changes = file_changes(old, new)
    print_heading("Files in DONT_CHANGE")
    for label, names in (("Added", changes.added), ("Removed", changes.removed), ("Changed", changes.changed)):
        print(f"  {label}: {len(names)}")
        for name in names[:SHOWN]:
            print(f"    {name}")
        if len(names) > SHOWN:
            print(f"    ... and {len(names) - SHOWN} more")


def _start_swap(launcher: Path, current: str) -> None:
    """Move the new launcher next to the update folder and start launcher_swap.py outside DONT_CHANGE."""
    new = UPDATE_DIR / "DONT_CHANGE"
    launcher.rename(new)
    backup = BACKUP_DIR / f"DONT_CHANGE-{current}-{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    helper = Path(tempfile.mkdtemp(prefix="pyapp_update_")) / "launcher_swap.py"
    shutil.copy2(Path(paths.SCRIPTS_DIR) / "standalone" / "launcher_swap.py", helper)
    setup = [os.environ.get("COMSPEC", "cmd.exe"), "/c", str(Path(paths.DONT_CHANGE_DIR) / "B" / "run.bat"), "setup"]
    # This Python runs the copied helper; it waits for this tool's console (the parent process).
    subprocess.Popen(  # noqa: S603
        [sys.executable, "-I", str(helper), paths.DONT_CHANGE_DIR, str(new), str(backup), str(os.getppid()), *setup],
        cwd=str(helper.parent),
        creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
        close_fds=True,
    )
    print_success("The new version is ready.")
    print_info(
        "Close this window (and the developer menu, if it is open) to finish: a new window then swaps\n"
        f"DONT_CHANGE and offers to run Setup. The previous version is kept in {backup}."
    )
