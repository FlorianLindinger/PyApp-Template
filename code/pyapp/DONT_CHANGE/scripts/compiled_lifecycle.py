"""Single-instance focus and restart for a Windows compiled app."""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Callable, Sequence

from .standalone.processes import matches_identity, process_identity

RESTART_FROM = "PYAPP_COMPILED_RESTART_FROM"
_RESTART_TIMEOUT = 30.0
_FOCUS_TIMEOUT = 5.0


def start(program: Path, focus: bool) -> None:
    """Wait for a restarting instance and claim this executable's single-instance slot."""
    if os.name != "nt":
        return
    _wait_for_restart()
    if not focus:
        return

    from .desktop.windows_focus import focus_instance
    from .runtime_state import ProcessRegistry

    # Use the outer EXE's path. One-file builds unpack into a fresh directory per run.
    executable = os.path.normcase(str(program.resolve()))
    identity = hashlib.sha256(os.fsencode(executable)).hexdigest()
    registry = ProcessRegistry(Path(os.environ["LOCALAPPDATA"]) / "PyApp" / "instances" / identity)
    until = time.monotonic() + _FOCUS_TIMEOUT
    while True:
        with registry.lock():
            records, _ = registry.records()
            if not records:
                registry.register()
                atexit.register(_remove, registry.remove)
                return
        if any(focus_instance(record) == "focused" for record in records) or time.monotonic() >= until:
            raise SystemExit(0)
        # A concurrent start can register before it has created its first window.
        time.sleep(0.1)


def restart(program: Path, arguments: Sequence[str], directory: str) -> None:
    """Start the outer EXE again, with the original arguments and working directory."""
    with process_identity(os.getpid()) as identity:
        if identity is None:
            raise RuntimeError("Cannot identify the running process to restart.")
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith(("_PYI", "_MEI", "NUITKA_ONEFILE"))
    }
    # The new bootloader must extract fresh files and must not reuse this run's temp directory.
    env.update({RESTART_FROM: json.dumps(identity), "PYINSTALLER_RESET_ENVIRONMENT": "1"})
    subprocess.Popen([str(program), *arguments], cwd=directory, env=env, close_fds=True)  # noqa: S603


# --- Private helpers ---


def _wait_for_restart() -> None:
    data = os.environ.pop(RESTART_FROM, "")
    if not data:
        return
    try:
        record = json.loads(data)
        pid = int(record["pid"])
    except (ValueError, KeyError, TypeError):
        return
    until = time.monotonic() + _RESTART_TIMEOUT
    while True:
        with process_identity(pid) as current:
            if current is None or not matches_identity(record, current):
                return
        if time.monotonic() >= until:
            # The original run is still alive. Starting anyway could open a second copy.
            raise SystemExit(1)
        time.sleep(0.1)


def _remove(remove: Callable[[], None]) -> None:
    with contextlib.suppress(OSError):
        remove()
