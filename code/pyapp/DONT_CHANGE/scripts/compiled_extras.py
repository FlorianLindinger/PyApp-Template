"""What developer_settings.py adds to a compiled app while it runs and when it ends.

The launcher does these jobs for folder starts. A compiled app does them itself: build_parts.py puts
the values into OPTIONS of the build's package, which calls the functions here. Windows only.
"""

from __future__ import annotations

import atexit
import contextlib
import hashlib
import json
import os
import shutil
import sys
import threading
import time
from pathlib import Path
from types import TracebackType
from typing import Any, Callable, Dict, List, Mapping, NoReturn, Optional, Sequence, Type

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
# Set by the start test of a build: that start must not change what Windows starts at sign-in.
TEST_START = "PYAPP_COMPILED_TEST_START"
MENU_ICON_PREFIX = "menu-"  # icon files in the build's package
_POLL_SECONDS = 0.2
_DEBOUNCE_SECONDS = 1.0


def keep_awake(prevent_sleep: bool, keep_display_awake: bool) -> None:
    """prevent_sleep and keep_display_awake: hold Windows' idle timers until the program ends."""
    if not (prevent_sleep or keep_display_awake):
        return

    def hold() -> None:
        from .standalone.power import set_awake

        # The request belongs to its thread. pyapp_api.keep_awake uses others and does not end this one.
        with contextlib.suppress(OSError):
            set_awake(prevent_sleep, keep_display_awake)
            threading.Event().wait()

    threading.Thread(target=hold, name="PyApp keep awake", daemon=True).start()


def start_with_windows(program: Path, name: str, enabled: bool) -> None:
    """Register or remove this program for the user's sign-in; an entry of another program stays.

    Refreshed at each start, so it follows a moved file. Switching it off in Windows' settings stays in effect.
    """
    if os.environ.pop(TEST_START, ""):
        return
    import winreg

    command = f'"{program}"'
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
        try:
            current = winreg.QueryValueEx(key, name)[0]
        except FileNotFoundError:
            current = ""
        if enabled and current != command:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, command)
        elif not enabled and current == command:
            winreg.DeleteValue(key, name)


def install_menu_icons(source: Path, target: Path) -> Path:
    """Copy the icons of the taskbar menu to a folder that stays; returns it.

    A single .exe unpacks into a temporary folder, but Windows reads the icons each time the menu opens.
    """
    icons = sorted(source.glob(MENU_ICON_PREFIX + "*.ico"))
    digest = hashlib.sha256()
    for icon in icons:
        digest.update(icon.name.encode("utf-8") + icon.read_bytes())
    # Windows keeps icons by path, so other icons need another folder.
    folder = target / digest.hexdigest()[:12]
    folder.mkdir(parents=True, exist_ok=True)
    for icon in icons:
        copy = folder / icon.name[len(MENU_ICON_PREFIX) :]
        if not copy.is_file() or copy.stat().st_size != icon.stat().st_size:
            shutil.copyfile(icon, copy)
    for old in target.iterdir():
        if old != folder:
            shutil.rmtree(old, ignore_errors=True)
    return folder


def menu_identity(program: Path) -> None:
    """Give a build that runs from a temporary folder an identity, so that Windows finds its menu again."""
    import ctypes

    from .standalone.app_jump_list import _app_id, _program_path

    if os.path.normcase(_program_path()) == os.path.normcase(str(program)) or _app_id():
        return
    digest = hashlib.sha256(os.fsencode(os.path.normcase(str(program)))).hexdigest()
    ctypes.WinDLL("shell32").SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(f"PyApp.Exe.{digest[:32]}"))


class MenuRequests:
    """The taskbar menu's entries that act on the running copies: each one is a file the entry writes."""

    def __init__(self, folder: Path) -> None:
        """``folder`` is shared by all running copies of this program (compiled_lifecycle.instance_folder)."""
        self.folder = folder
        self.actions: Dict[str, Callable[[], object]] = {}

    def path(self, action: str) -> Path:
        """The file that asks for ``action``. The menu's command needs the space (app_jump_list.py)."""
        return self.folder / f"menu {action}"

    def watch(self, actions: Mapping[str, Callable[[], object]]) -> None:
        """Run an action each time its file changes, on a background thread."""
        # Not deleted after reading: every running copy has to see the change.
        self.actions = dict(actions)
        seen = {action: self._stamp(action) for action in self.actions}
        if self.actions:
            threading.Thread(target=self._run, args=(seen,), name="PyApp menu", daemon=True).start()

    def _stamp(self, action: str) -> int:
        with contextlib.suppress(OSError):
            return self.path(action).stat().st_mtime_ns
        return 0

    def _run(self, seen: Dict[str, int]) -> None:
        last = dict.fromkeys(self.actions, 0.0)
        while True:
            time.sleep(_POLL_SECONDS)
            for action, run in self.actions.items():
                stamp = self._stamp(action)
                if stamp == seen[action]:
                    continue
                seen[action] = stamp
                # Creating and filling the file can count as two changes.
                if not stamp or time.monotonic() - last[action] < _DEBOUNCE_SECONDS:
                    continue
                last[action] = time.monotonic()
                with contextlib.suppress(Exception):  # an extra must not end the thread
                    run()


class WindowActions:
    """Minimize to tray and Always on top for this program's windows, or its classic console."""

    def __init__(self, name: str, icon: str, state: Path, notify_tray: bool, on_stop: Callable[[], None]) -> None:
        self.name, self.icon, self.state = name, icon, state
        self.notify_tray, self.on_stop = notify_tray, on_stop
        self._tray: Any = None

    def minimize_to_tray(self) -> None:
        """Hide all windows behind one tray icon."""
        from . import app_api_support
        from .desktop.windows_focus import mark_shown
        from .diagnostics import note_ignored
        from .standalone.system_tray import MinimizeToTray

        windows = self._windows()
        if not windows:
            return
        for hwnd in windows:
            mark_shown(hwnd)
        tray = app_api_support._tray_controller  # of pyapp_api, which would add a second icon
        if tray is None or tray.target not in windows or not tray.thread.is_alive():
            tray = self._tray
        if tray is None or tray.target not in windows or not tray.thread.is_alive():
            tray = MinimizeToTray(windows[0], self.name, self.icon, self.on_stop, note_ignored)
            tray.minimize_on_iconic = False  # an ordinary minimize stays ordinary
            tray.notify = self.notify_tray
            tray.start()
            self._tray = tray
        tray.extra_windows = [hwnd for hwnd in windows if hwnd != tray.target]
        tray.request_minimize()

    def toggle_on_top(self) -> None:
        """Switch all windows and remember it for the next start."""
        from .desktop.app_window_settings import is_topmost, set_topmost
        from .desktop.win_notifications import show

        windows = self._windows()
        if not windows:
            return
        on = not all(is_topmost(hwnd) for hwnd in windows)
        for hwnd in windows:
            set_topmost(hwnd, on)
        with contextlib.suppress(OSError):
            self.state.write_text(json.dumps({"windows": on}), encoding="utf-8")
        from .actions.always_on_top import notice

        show(*notice(self.name, on, "windows"), notification_id(), display_name=self.name, compiled=True)

    def _windows(self) -> List[int]:
        from .app_api_support import own_window
        from .desktop.windows_focus import app_windows

        console = own_window()  # without a window of its own: the classic console
        return app_windows({os.getpid()}) or ([console] if console else [])


def remembered_on_top(state: Path, setting: bool) -> bool:
    """The last choice in the taskbar menu, else app_window_always_on_top."""
    with contextlib.suppress(OSError, ValueError, AttributeError):
        choice = json.loads(state.read_text(encoding="utf-8")).get("windows")
        if isinstance(choice, bool):
            return choice
    return setting


def notification_id() -> str:
    """The identity under which Windows shows this program's notifications."""
    from .. import app_api

    return app_api._compiled_notification_id(app_api._compiled_program())


class EndActions:
    """on_success and on_failure: sound, notification, and opening the log or crash log."""

    def __init__(
        self, name: str, options: Mapping[str, Any], package: Path, stop_request: str, log_file: Callable[[], str]
    ) -> None:
        """Watch how the main script ends. Create it before the logs start: their end comes first then.

        Parameters
        ----------
        name
            The program's name.
        options
            OPTIONS of the build: "success" and "failure" (lists of actions), "sounds", "texts" and "logs".
        package
            The folder with the sound files of the build.
        stop_request
            The file that a requested stop writes; nothing happens after one.
        log_file
            Returns the path of the log, "" without one.
        """
        self.name, self.options, self.package = name, options, package
        self.stop_request, self.log_file = stop_request, log_file
        self.outcome: Optional[str] = "success"  # None: nothing (more) to do
        self.message = f"{name} finished successfully."
        self._previous_hook = sys.excepthook
        self._exit = sys.exit
        sys.excepthook = self._hook
        if options["success"] or options["failure"]:
            sys.exit = self._watched_exit
            atexit.register(self.finish)

    def crashed(self, crash_log: Optional[Path], message: str) -> bool:
        """The main script ended with an error: run the actions; True when no message may wait for a click."""
        from .compiled_lifecycle import will_restart

        self.outcome, self.message = "failure", message
        self.finish(crash_log)
        return will_restart()

    def finish(self, crash_log: Optional[Path] = None) -> None:
        """Run the actions of the outcome once."""
        outcome, self.outcome = self.outcome, None
        if outcome is None or (self.stop_request and Path(self.stop_request).exists()):
            return
        actions: Sequence[str] = self.options[outcome]
        log = self.log_file()
        log = log if log and Path(log).is_file() else ""  # a log without prints is deleted
        for action, path in (("open_log", log), ("open_crash_log", str(crash_log or ""))):
            if action in actions and path:
                with contextlib.suppress(OSError):
                    os.startfile(path)  # noqa: S606 - this program's own log
        if "notify" in actions:
            with contextlib.suppress(Exception):
                self._notify(outcome, log, str(crash_log or ""))
        if "sound" in actions:
            self._play(self.options["sounds"].get(outcome, ""))

    # --- Private helpers ---

    def _hook(self, kind: Type[BaseException], error: BaseException, trace: Optional[TracebackType]) -> None:
        from .compiled_lifecycle import no_restart
        from .standalone.app_logs import _in_main_script

        self._previous_hook(kind, error, trace)
        if trace is None or not _in_main_script(trace):
            return  # e.g. a button's function; the program continues
        if issubclass(kind, KeyboardInterrupt):
            self.outcome = None
            no_restart()
            return
        if issubclass(kind, ModuleNotFoundError):
            no_restart()  # it would be missing again
        if not self.options["logs"]:  # else app_logs calls crashed() with the crash log
            self.crashed(None, f"{kind.__name__}: {error}")

    def _watched_exit(self, status: Any = None, /) -> NoReturn:
        if threading.current_thread() is threading.main_thread() and self.outcome is not None:
            failed = status not in (None, 0)
            self.outcome = "failure" if failed else "success"
            code = status if isinstance(status, int) else 1
            text = status if isinstance(status, str) else f"{self.name} ended with exit code {code}."
            self.message = text if failed else f"{self.name} finished successfully."
        self._exit(status)

    def _notify(self, outcome: str, log: str, crash_log: str) -> None:
        from .desktop.win_notifications import render_text, show

        values = {"outcome": outcome, "message": self.message, "log_path": log, "crash_log_path": crash_log}
        texts = self.options["texts"]
        show(
            render_text(texts["title"], values),
            render_text(texts[outcome], values),
            notification_id(),
            log_path=log,
            crash_log_path=crash_log,
            display_name=self.name,
            compiled=True,
            wait=False,
        )

    def _play(self, sound: str) -> None:
        if not sound:
            return
        import winsound

        path = Path(os.path.expandvars(sound))
        with contextlib.suppress(RuntimeError):
            winsound.PlaySound(
                str(path if path.is_absolute() else self.package / path), winsound.SND_FILENAME | winsound.SND_NODEFAULT
            )
