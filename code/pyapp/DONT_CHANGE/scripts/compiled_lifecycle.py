"""Window and process lifecycle for a Windows compiled app."""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Dict, Sequence, Set, Tuple

from .standalone.processes import matches_identity, process_identity

RESTART_FROM = "PYAPP_COMPILED_RESTART_FROM"
RECOVERY_STAGE = "PYAPP_COMPILED_RECOVERY_STAGE"
_FAULT_LOCATION = "PYAPP_COMPILED_FAULT_LOCATION"
_RESTART_TIMEOUT = 30.0
_FOCUS_TIMEOUT = 5.0


def start(program: Path, name: str, policy: str, stop_timeout: float) -> Tuple[str, Path]:
    """Wait for a restarting instance and claim this executable's single-instance slot."""
    _wait_for_restart()

    from .app_api_support import forward_start
    from .desktop.windows_focus import focus_instance
    from .instance_policy import decide
    from .runtime_state import ProcessRegistry

    # Use the outer EXE's path. One-file builds unpack into a fresh directory per run.
    executable = os.path.normcase(str(program.resolve()))
    identity = hashlib.sha256(os.fsencode(executable)).hexdigest()
    root = Path(os.environ["LOCALAPPDATA"]) / "PyApp" / "instances" / identity
    registry = ProcessRegistry(root)
    until = time.monotonic() + _FOCUS_TIMEOUT
    allowed: Set[int] = set()
    while True:
        with registry.lock():
            records, _ = registry.records()
            if policy == "allow" or all(record["pid"] in allowed for record in records):
                run = tempfile.TemporaryDirectory(prefix="pyapp-run-")
                atexit.register(run.cleanup)
                registry.register(run_dir=run.name, compiled=True)
                atexit.register(_remove, registry.remove)
                from pyapp.DONT_CHANGE.pyapp_settings import STOP_REQUEST_FILE_NAME

                directory = Path(run.name)
                return str(directory / STOP_REQUEST_FILE_NAME), directory
        if policy == "focus":
            # A concurrent start can register before it has created its first window.
            if not any(focus_instance(record) == "focused" for record in records) and time.monotonic() < until:
                time.sleep(0.1)
                continue
            decision = "cancel"
        else:
            decision = decide(policy, records, name)
        if decision == "cancel":
            for record in records:
                if record.get("run_dir"):
                    with contextlib.suppress(OSError):  # the other app may close while a start is being forwarded
                        forward_start(sys.argv[1:], str(Path.cwd()), Path(record["run_dir"]))
            raise SystemExit(0)
        if decision == "replace":
            _, _, failures = registry.stop(stop_timeout)
            if failures:
                raise RuntimeError("\n".join(failures))
        else:
            allowed.update(record["pid"] for record in records)


def manage_windows(
    name: str,
    options: Dict[str, Any],
    mode: str,
    icon: Path,
    placement: Path,
    stop_request: str,
) -> None:
    """Apply the folder launcher's GUI defaults to windows owned by the frozen program."""
    from .app_api_support import close_to_tray
    from .desktop.app_window_settings import manage_app_windows
    from .desktop.windows_focus import app_windows

    def apply_first_window() -> None:
        pids = {os.getpid()}
        windows = app_windows(pids) + app_windows(pids, hidden=True)
        if not windows:
            return
        if options["close_to_tray"]:
            close_to_tray(windows[0], name, str(icon), stop_request, options["tray_notification"])

    settings = SimpleNamespace(program_name=name, **options)
    threading.Thread(
        target=manage_app_windows,
        args=(settings, mode, lambda: {os.getpid()}, lambda: True),
        kwargs={
            "compiled_icon": str(icon),
            "compiled_placement": str(placement),
            "on_first_window": apply_first_window if options["close_to_tray"] else None,
            "poll_seconds": 0.1,
        },
        name="PyApp compiled windows",
        daemon=True,
    ).start()


def watch_stop(stop_request: str, cleanup: Callable[[], None]) -> None:
    """Handle a replace request once the optional cooperative cleanup phase finishes."""
    import _thread
    import ctypes

    from .desktop.windows_focus import app_windows

    def stop() -> None:
        path = Path(stop_request)
        while True:
            with contextlib.suppress(OSError):
                if path.read_text(encoding="utf-8") == "stop":
                    break
            time.sleep(0.1)
        cleanup()
        pids = {os.getpid()}
        windows = app_windows(pids) + app_windows(pids, hidden=True)
        if not windows:
            _thread.interrupt_main()
            return
        from ctypes import wintypes

        post = ctypes.WinDLL("user32").PostMessageW
        post.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        for hwnd in windows:
            post(hwnd, 0x0010, 0, 0)  # WM_CLOSE, with the stop request bypassing close prompts

    threading.Thread(target=stop, name="PyApp compiled Stop", daemon=True).start()


def restart(program: Path, arguments: Sequence[str], directory: str) -> None:
    """Start the outer EXE again, with the original arguments and working directory."""
    with process_identity(os.getpid()) as identity:
        if identity is None:
            raise RuntimeError("Cannot identify the running process to restart.")
    env = _outer_environment()
    env[RESTART_FROM] = json.dumps(identity)
    subprocess.Popen([str(program), *arguments], cwd=directory, env=env, close_fds=True)  # noqa: S603


def supervise_recovery(
    program: Path, script: Path, folder: str, main_args: Sequence[str], close_splash: Callable[[], object]
) -> None:
    """Run the app and, after a native interpreter crash, run the bundled recovery script once."""
    from .standalone.processes import exit_code_looks_like_interpreter_crash

    stage = os.environ.pop(RECOVERY_STAGE, "")
    if stage == "child" or (not stage and os.environ.get("CRASH_RECOVERY") == "1"):
        return
    close_splash()
    if stage == "recover":
        import runpy

        sys.argv = [str(script), *main_args, *sys.argv[1:], "crashed"]
        log = Path(os.environ["CRASH_RECOVERY_LOG"])
        with log.open("a", encoding="utf-8") as stream, contextlib.redirect_stdout(stream), contextlib.redirect_stderr(
            stream
        ):
            try:
                runpy.run_path(str(script), run_name="__main__")
            except Exception:
                import traceback

                traceback.print_exc()
                raise SystemExit(1) from None
        raise SystemExit(0)
    arguments = [str(program), *sys.argv[1:]]
    env = _outer_environment()
    env[RECOVERY_STAGE] = "child"
    with tempfile.TemporaryDirectory(prefix="pyapp-fault-") as directory:
        location = Path(directory) / "location"
        child_env = {**env, _FAULT_LOCATION: str(location)}
        code = _wait_for_app(arguments, child_env)
        crashed = exit_code_looks_like_interpreter_crash(code) or _has_fault(location)
    if crashed:
        _start_recovery(arguments, env, program, folder, code)
    raise SystemExit(code - 2**32 if code >= 2**31 else code)


def record_fault_location(log_file: str) -> None:
    """Tell the supervisor where faulthandler writes, even for a console build without redirected logs."""
    location = os.environ.pop(_FAULT_LOCATION, "")
    if not location:
        return
    pointer = Path(location)
    if log_file:
        pointer.write_text(log_file, encoding="utf-8")
        return
    import faulthandler

    fault_file = pointer.with_suffix(".log")
    stream = fault_file.open("w", encoding="utf-8")
    atexit.register(stream.close)
    faulthandler.enable(stream)
    atexit.register(faulthandler.disable)
    pointer.write_text(str(fault_file), encoding="utf-8")


def _has_fault(location: Path) -> bool:
    from .standalone.app_logs import native_fault_text

    try:
        return bool(native_fault_text(Path(location.read_text(encoding="utf-8"))))
    except (OSError, ValueError):
        return False


def _wait_for_app(arguments: Sequence[str], env: Dict[str, str]) -> int:
    # Ctrl+C is delivered to both processes. The app handles it according to developer settings.
    child = subprocess.Popen(arguments, env=env, close_fds=True)  # noqa: S603
    while True:
        try:
            return child.wait()
        except KeyboardInterrupt:
            continue


def _start_recovery(arguments: Sequence[str], env: Dict[str, str], program: Path, folder: str, code: int) -> None:
    recovery = Path(os.environ["LOCALAPPDATA"]) / "PyApp" / "recovery" / folder
    recovery.mkdir(parents=True, exist_ok=True)
    env.update(
        {
            RECOVERY_STAGE: "recover",
            "CRASH_RECOVERY": "1",
            "CRASH_EXIT_CODE": str(code),
            "CRASH_MAIN_SCRIPT": str(program),
            "CRASH_RECOVERY_LOG": str(recovery / f"{time.time_ns()}.log"),
            "PYINSTALLER_SUPPRESS_SPLASH_SCREEN": "1",
        }
    )
    subprocess.Popen(arguments, env=env, stdin=subprocess.DEVNULL, close_fds=True)  # noqa: S603


def _outer_environment() -> Dict[str, str]:
    # The new bootloader must extract fresh files and must not reuse this run's temp directory.
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith(("_PYI", "_MEI", "NUITKA_ONEFILE"))
    }
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return env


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
