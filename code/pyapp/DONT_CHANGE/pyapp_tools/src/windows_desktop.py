"""Interactive checks for the disposable Windows guest. Never drive the host desktop."""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import statistics
import subprocess
import time
from ctypes import wintypes
from pathlib import Path
from typing import List, Set, Tuple

import test_fresh_clone as fresh

TITLE = "PyApp-Template"
USER = ctypes.windll.user32
USER.FindWindowW.restype = wintypes.HWND
USER.FindWindowExW.argtypes = [wintypes.HWND, wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR]
USER.FindWindowExW.restype = wintypes.HWND
USER.WindowFromPoint.argtypes = [wintypes.POINT]
USER.WindowFromPoint.restype = wintypes.HWND
KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
KERNEL.OpenProcess.restype = ctypes.c_void_p
# Inject only the test controls. Leave the actual example buttons and launcher window hooks intact.
CONTROLS = """
    import os
    import subprocess
    import sys
    from pathlib import Path
    folder = Path(__file__).parent
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"], creationflags=subprocess.CREATE_NO_WINDOW)
    ticket = folder / f"{os.getpid()}.started"
    ticket.with_suffix(".tmp").write_text(str(child.pid), encoding="ascii")
    ticket.with_suffix(".tmp").replace(ticket)
    def poll():
        request = folder / "request"
        if request.exists():
            action = request.read_text(encoding="ascii")
            request.unlink()
            if action == "tray":
                pyapp_api.minimize_to_tray(False)
            if action == "notify":
                ok = pyapp_api.notify("PyApp desktop probe", "Notification check", via="tray")
                (folder / "notification").write_text(str(ok), encoding="ascii")
        root.after(100, poll)
    poll()
    root.mainloop()
"""


def exercise(project: Path, output: Path) -> None:
    """Drive the example window, real shortcuts, instance dialogs and browser input."""
    if output != Path(r"\\VBOXSVR\PyAppOutput") or not Path(r"\\VBOXSVR\PyAppInput\launcher.zip").is_file():
        raise RuntimeError("The desktop check requires a disposable VirtualBox guest.")
    code = project / "code"
    settings = code / "pyapp/developer_settings.py"
    original = settings.read_text(encoding="utf-8")
    demo = (code / "pyapp/DONT_CHANGE/data/project_files/code/main.py").read_text(encoding="utf-8")
    if demo.count("    root.mainloop()") != 1:
        raise RuntimeError("Update the guest probe for the example's new event loop.")
    script = code / "main.py"
    script.write_text(demo.replace("    root.mainloop()", CONTROLS), encoding="utf-8")
    samples: List[float] = []

    def policy(name: str) -> None:
        settings.write_text(
            original + f'\napp_window_always_on_top = True\ninstance_policy = "{name}"\n', encoding="utf-8"
        )

    def start(kind: str = "No-Terminal") -> None:
        # Only the named shortcuts created in this guest by the tested Setup.
        os.startfile(project / f"{TITLE} ({kind}).lnk")  # noqa: S606

    def tickets() -> List[Path]:
        return sorted(code.glob("*.started"))

    def wait_for_count(count: int) -> None:
        if not fresh.wait_until(lambda: len(tickets()) == count, 60):
            raise RuntimeError(f"Expected {count} starts, saw {len(tickets())}.")

    def stop() -> None:
        start("STOP")
        for ticket in tickets():
            for pid in (int(ticket.stem), int(ticket.read_text(encoding="ascii"))):
                _wait_for_exit(pid)
            ticket.unlink()
        if not fresh.wait_until(lambda: fresh.no_instance_left(project) and not _tray_window(), 30):
            raise RuntimeError("Orphan launcher registration or tray window.")

    policy("allow")
    for run in range(4):
        started = time.monotonic()
        start()
        wait_for_count(1)
        pid = int(tickets()[0].stem)
        window = _wait_for_window(pid)
        if run:
            samples.append(time.monotonic() - started)
            if not fresh.wait_until(lambda window=window: _at_position(window, 100, 120), 5):
                rect = _bounds(window)
                saved = project / "code/pyapp/generated/app_window_placement.json"
                placement = saved.read_text(encoding="utf-8") if saved.is_file() else "(missing)"
                raise RuntimeError(f"Window placement was not restored: {rect.left}, {rect.top}; saved {placement}")
        if not USER.SendMessageW(window, 0x7F, 1, 0) or not USER.GetWindowLongW(window, -20) & 8:
            raise RuntimeError("Expected a window icon and WS_EX_TOPMOST.")
        USER.MoveWindow(window, 100, 120, 420, 300, True)
        if run == 0:
            _check_icon(project, window)
            _capture(project, output, "example", window)
            _capture(project, output, "jump-list", window)
            USER.ShowWindow(window, 6)
            if not fresh.wait_until(lambda window=window: bool(USER.IsIconic(window)), 5):
                raise RuntimeError("Minimize failed.")
            USER.ShowWindow(window, 9)
            if not fresh.wait_until(lambda window=window: not USER.IsIconic(window), 5):
                raise RuntimeError("Restore failed.")
            _tray_cycles(project, output, window, pid)
            _request(code, "notify")
            response = code / "notification"
            if not fresh.wait_until(response.exists, 10) or response.read_text(encoding="ascii") != "True":
                raise RuntimeError("Windows rejected the notification.")
            _capture(project, output, "notification", window)
        stop()
    metrics = {"median": statistics.median(samples), "seconds": samples}
    print("PASS Window title, icon, placement, topmost, tray, Stop and child cleanup", metrics)
    (output / "startup.json").write_text(json.dumps(metrics), encoding="utf-8")
    start()
    start()
    wait_for_count(2)
    stop()
    start()
    wait_for_count(1)
    first = tickets()[0]
    hwnd = _wait_for_window(int(first.stem))
    for mode in ("prevent", "ask"):
        policy(mode)
        start()
        dialog, buttons = _wait_for_dialog_buttons(mode)
        _capture(project, output, mode, dialog)
        _click_dialog_button(buttons[-1])  # Close or Cancel
        if not fresh.wait_until(lambda dialog=dialog: not USER.IsWindow(dialog), 10):
            raise RuntimeError(f"The {mode} dialog did not close.")
        if len(tickets()) != 1 or not USER.IsWindow(hwnd):
            raise RuntimeError(f"{mode} did not keep the original instance.")
        _request(code, "tray")
        if not fresh.wait_until(lambda: not USER.IsWindowVisible(hwnd), 10):
            raise RuntimeError("The tray did not hide the window.")
        start()
        _, buttons = _wait_for_dialog_buttons(mode)
        _click_dialog_button(buttons[0])  # Show the running app
        if not fresh.wait_until(lambda: bool(USER.IsWindowVisible(hwnd)), 10) or len(tickets()) != 1:
            raise RuntimeError(f"{mode} did not bring the window back from the system tray.")
    policy("focus")
    USER.ShowWindow(hwnd, 6)
    start()
    if not fresh.wait_until(lambda: not USER.IsIconic(hwnd), 30) or len(tickets()) != 1:
        raise RuntimeError("Focus did not restore the running instance.")
    policy("replace")
    start()
    wait_for_count(2)
    _wait_for_exit(int(first.stem))
    _wait_for_exit(int(first.read_text(encoding="ascii")))
    first.unlink()
    stop()
    print("PASS Concurrent starts and allow, prevent, ask, focus, replace")
    policy("allow")
    reply = code / "reply"
    script.write_text(
        'from pathlib import Path\nanswer = input("Enter test number: ")\n'
        'Path(__file__).with_name("reply").write_text(answer, encoding="ascii")\n',
        encoding="utf-8",
    )
    from pyapp.DONT_CHANGE import pyapp_settings as paths

    runs = Path(paths.RUNS_DIR)
    previous = set(runs.iterdir())
    # Edge's first-run overlay accepts the keystrokes while the terminal behind it is already connected.
    browser = guest_browser()
    if browser:
        print("Using a disposable Edge profile for the browser shortcut")
        os.environ["BROWSER"] = browser
    try:
        start("Browser")
    finally:
        if browser:
            del os.environ["BROWSER"]
    # The watchdog can wait up to 120 s for the browser before registering the instance.
    # Wait for the wrapper's input() event so keystrokes cannot precede the prompt.
    if not fresh.wait_until(lambda: browser_waiting(runs, previous, paths.BROWSER_UI_FILE_NAME), 150):
        _keep_runs(runs, previous, output)
        raise RuntimeError(
            "Browser terminal did not reach input(). Check the guest desktop, the default browser and browser-runs."
        )
    _capture(project, output, "browser")
    if not fresh.wait_until(reply.exists, 30) or reply.read_text(encoding="ascii") != "4826":
        _keep_runs(runs, previous, output)
        raise RuntimeError("Browser input did not reach Python. Check browser.png for first-run or focus prompts.")
    if not fresh.wait_until(lambda: fresh.no_instance_left(project), 30):
        raise RuntimeError("Browser launcher did not exit.")
    print("PASS Browser shortcut, keyboard input and shutdown")


def guest_browser() -> str:
    """Select a fresh profile only for Edge in the disposable Windows guest."""
    import winreg

    if os.environ.get("BROWSER"):
        return ""
    choice = r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\http\UserChoice"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, choice) as key:
            if winreg.QueryValueEx(key, "ProgId")[0] != "MSEdgeHTM":
                return ""
    except FileNotFoundError:
        pass  # A fresh Windows 11 account defaults to Edge.
    for variable in ("ProgramFiles(x86)", "ProgramFiles"):
        if variable not in os.environ:
            continue
        edge = Path(os.environ[variable]) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_file():
            profile = Path(os.environ["TEMP"]) / "PyApp test/Edge"
            # webbrowser.get splits the command with shlex. A trailing & launches asynchronously.
            return (
                f'"{edge.as_posix()}" --no-first-run --no-default-browser-check '
                f'--user-data-dir="{profile.as_posix()}" --app=%s &'
            )
    return ""


def browser_waiting(runs: Path, previous: Set[Path], filename: str) -> bool:
    """Check only the new browser run, ignoring incomplete writes to its UI stream."""
    for folder in set(runs.iterdir()) - previous:
        try:
            lines = (folder / filename).read_bytes().splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                request = json.loads(line)
            except ValueError:
                continue
            if isinstance(request, dict) and request.get("input") is True:
                return True
    return False


def answer_package_recovery(project: Path, output: Path) -> None:
    """Answer the failure console in the disposable guest and capture the recovery menu."""
    _capture(project, output, "package-recovery")


# --- Private helpers ---


def _check_icon(project: Path, window: int) -> None:
    from pyapp.DONT_CHANGE.scripts.desktop import app_window_settings as icons

    expected = icons._load_icon(str(project / "code/pyapp/icons/icon.ico"), 11, 12)
    try:
        pixels = icons._render(expected)
        if not pixels or not fresh.wait_until(lambda: icons._render(icons._window_icon(window)) == pixels, 5):
            raise RuntimeError("The live window icon differs from icon.ico.")
    finally:
        USER.DestroyIcon(expected)


def _keep_runs(runs: Path, previous: Set[Path], output: Path) -> None:
    """Copy the runs a failed check started (UI stream, logs) to output/browser-runs as evidence."""
    for folder in set(runs.iterdir()) - previous:
        try:
            shutil.copytree(folder, output / "browser-runs" / folder.name)
        except OSError as error:  # files still open in the guest; keep what could be copied
            print(f"Could not copy all of {folder.name}: {error}")


def _capture(project: Path, output: Path, action: str, window: int = 0) -> None:
    env = dict(
        os.environ,
        PROBE_PROJECT=str(project),
        PROBE_IMAGE=str(output / (action + ".png")),
        PROBE_WINDOW=str(window),
        PROBE_ACTION=action,
        PROBE_TASKBAR=str(USER.FindWindowW("Shell_TrayWnd", None)),
    )
    script = Path(__file__).with_name("windows_ui.ps1").read_text(encoding="utf-8")
    # The menu and browser can each take 90 s to appear, plus PowerShell startup and capture.
    timeout = 150 if action in ("package-recovery", "browser") else 60
    print(f"Waiting for {action} in the guest (up to {timeout} s)")
    try:
        # Trusted guest-side script and fixed actions. No project paths interpolated as commands.
        subprocess.run(  # noqa: S603
            [
                str(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                script,
            ],
            env=env,
            timeout=timeout,
            check=True,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Guest UI check {action} timed out after {timeout} s.") from None
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"Guest UI check {action} failed (PowerShell exit {error.returncode}).") from None


def _request(code: Path, action: str) -> None:
    temporary = code / "command.tmp"
    temporary.write_text(action, encoding="ascii")
    temporary.replace(code / "request")


def _wait_for_exit(pid: int) -> None:
    handle = KERNEL.OpenProcess(0x100000, False, pid)
    if not handle and ctypes.get_last_error() != 87:  # ERROR_INVALID_PARAMETER means the PID has gone
        raise ctypes.WinError(ctypes.get_last_error())
    if handle:
        try:
            if KERNEL.WaitForSingleObject(ctypes.c_void_p(handle), 30000) != 0:
                raise RuntimeError(f"Process {pid} survived Stop.")
        finally:
            KERNEL.CloseHandle(ctypes.c_void_p(handle))


def _bounds(window: int) -> wintypes.RECT:
    rect = wintypes.RECT()
    if not USER.GetWindowRect(window, ctypes.byref(rect)):
        raise ctypes.WinError()
    return rect


def _wait_for_dialog_buttons(mode: str) -> Tuple[int, List[int]]:
    """The instance dialog and its buttons from top to bottom."""
    # Prevent offers Show and Close; ask offers Show, Open another, Restart and Cancel. Look for actual
    # visible controls because the desktop can expose multiple native dialogs with the same title.
    expected = 2 if mode == "prevent" else 4
    deadline = time.monotonic() + 30
    seen = "no dialog"
    while time.monotonic() < deadline:
        dialog = USER.FindWindowExW(None, None, "#32770", TITLE)
        while dialog:
            buttons = _visible_buttons(dialog)
            if USER.IsWindowVisible(dialog) and len(buttons) == expected:
                return dialog, sorted(buttons, key=lambda hwnd: _bounds(hwnd).top)
            if USER.IsWindowVisible(dialog):
                seen = f"a dialog with {len(buttons)} buttons"
            dialog = USER.FindWindowExW(None, dialog, "#32770", TITLE)
        time.sleep(0.1)
    # Which of the two it was tells a slow start from a policy offering other choices.
    raise RuntimeError(f"Missing visible buttons in the {mode} dialog: found {seen}, expected {expected} buttons.")


def _visible_buttons(dialog: int) -> List[int]:
    # A task dialog nests its buttons several windows deep.
    found: List[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _param: int) -> bool:
        name = ctypes.create_unicode_buffer(16)
        USER.GetClassNameW(hwnd, name, len(name))
        if name.value == "Button" and USER.IsWindowVisible(hwnd):
            found.append(hwnd)
        return True

    USER.EnumChildWindows(wintypes.HWND(dialog), visit, 0)
    return found


def _click_dialog_button(button: int) -> None:
    rect = _bounds(button)
    point = wintypes.POINT((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
    if not USER.SetCursorPos(point.x, point.y) or USER.WindowFromPoint(point) != button:
        raise RuntimeError("The expected instance policy button is obscured.")
    USER.mouse_event(0x0002, 0, 0, 0, 0)  # left button down
    USER.mouse_event(0x0004, 0, 0, 0, 0)  # left button up


def _at_position(window: int, left: int, top: int) -> bool:
    rect = _bounds(window)
    return abs(rect.left - left) <= 12 and abs(rect.top - top) <= 12


def _wait_for_window(pid: int) -> int:
    def ready() -> bool:
        window = USER.FindWindowW("TkTopLevel", TITLE)
        owner = wintypes.DWORD()
        USER.GetWindowThreadProcessId(window, ctypes.byref(owner))
        return owner.value == pid and bool(USER.IsWindowVisible(window)) and bool(USER.GetWindowLongW(window, -20) & 8)

    if not fresh.wait_until(ready, 30):
        raise RuntimeError(f"Missing topmost Tk window for PID {pid}.")
    return USER.FindWindowW("TkTopLevel", TITLE)


def _tray_window() -> int:
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(hwnd: int, _param: int) -> bool:
        name = ctypes.create_unicode_buffer(128)
        USER.GetClassNameW(hwnd, name, len(name))
        if name.value.startswith("PyAppTray_"):
            found.append(hwnd)
            return False
        return True

    USER.EnumWindows(visit, 0)
    return found[0] if found else 0


def _resources(pid: int) -> Tuple[int, int]:
    # Query working set and live handles of this example PID only.
    report = subprocess.check_output(  # noqa: S603
        [
            str(Path(os.environ["SYSTEMROOT"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            f"$p=Get-Process -Id {pid} -ErrorAction Stop; Write-Output $p.HandleCount $p.WorkingSet64",
        ],
        timeout=20,
    )
    handles, memory = report.split()
    return int(handles), int(memory)


def _registered(window: int) -> bool:
    class Identifier(ctypes.Structure):
        _fields_ = [
            ("size", wintypes.DWORD),
            ("window", wintypes.HWND),
            ("icon", wintypes.UINT),
            ("guid", ctypes.c_byte * 16),
        ]

    identity = Identifier(ctypes.sizeof(Identifier), window, 1)
    rect = wintypes.RECT()
    return ctypes.windll.shell32.Shell_NotifyIconGetRect(ctypes.byref(identity), ctypes.byref(rect)) >= 0


def _tray_cycles(project: Path, output: Path, window: int, pid: int) -> None:
    before = (0, 0)
    for count in range(6):
        _request(project / "code", "tray")
        if not fresh.wait_until(lambda: not USER.IsWindowVisible(window) and bool(_tray_window()), 10):
            raise RuntimeError("The tray did not hide the window.")
        tray = _tray_window()
        if not fresh.wait_until(lambda tray=tray: _registered(tray), 5):
            raise RuntimeError("Shell did not register the tray icon.")
        if not count:
            _capture(project, output, "tray")
        USER.PostMessageW(_tray_window(), 0x8001, 1, 0x202)
        if not fresh.wait_until(lambda: bool(USER.IsWindowVisible(window)), 10):
            raise RuntimeError("Tray restore failed.")
        if not fresh.wait_until(lambda tray=tray: not _registered(tray), 5):
            raise RuntimeError("The tray icon remained after restore.")
        if not count:
            before = _resources(pid)
    after = _resources(pid)
    print("Tray cycles, handles and working set", before, after)
    if after[0] - before[0] > 20 or after[1] - before[1] > 32 * 1024 * 1024:
        raise RuntimeError("Excessive handle or memory growth across tray cycles.")
