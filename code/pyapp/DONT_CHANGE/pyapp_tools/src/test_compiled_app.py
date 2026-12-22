"""Build one program with each compiler and use everything the launcher adds to compiled apps.

    test_compiled_app.bat                both compilers
    test_compiled_app.bat pyinstaller    only this one (faster)

Each program is a single .exe without a console, started without Python and uv on PATH. It checks its
version details, a module loaded by name, worker processes, the log, the license texts, installing and
deleting a package, launcher and EXE settings parity, the crash messages of a Python error and of an interpreter crash, and uninstalling.

Windows opens for a moment and the checks answer them: leave the PC alone for that minute. The program has
a unique name; its disposable data folder and its files in AppData and in the Recycle Bin are removed afterwards.
Needs the internet for the package. Nuitka needs a C compiler or downloads one.
"""

from __future__ import annotations

import argparse
import contextlib
import ctypes
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from ctypes import wintypes
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

import _ui
from _paths import CODE_DIR, DONT_CHANGE_DIR, VENV_PYTHON
from test_compilation_presets import copy_launcher

sys.path.insert(0, str(CODE_DIR))
from pyapp.DONT_CHANGE.scripts.dev_tools import build_jump_list, build_parts, compilation, compile_presets
from pyapp.DONT_CHANGE.scripts.dev_tools.named_modules import OPTIONS, named_modules
from pyapp.DONT_CHANGE.scripts.standalone.app_logs import CRASH_LOGS, LOGS
from pyapp.DONT_CHANGE.scripts.standalone.processes import terminate_tree
from pyapp.DONT_CHANGE.scripts.standalone.user_state import locations, open_state

PRESETS = {"pyinstaller": "pyinstaller-exe", "nuitka": "nuitka-exe"}
VERSION = "1.2.3"
PACKAGE = "iniconfig"  # small, without dependencies
RUN_TIMEOUT_SECONDS = 240  # first start is scanned; installing downloads uv and Python
MAIN = f'''"""Does what EXE_PROBE_TEST says and writes what it found into EXE_PROBE_RESULT."""
import importlib
import json
import multiprocessing
import os
import sys
import threading
import time
from pathlib import Path

import pyapp_api

PLUGIN = "plugins.by_name"


def work(number):
    return number * 2


def package_in_worker(_):
    return importlib.import_module("{PACKAGE}").__name__


def use_features():
    info = pyapp_api.runtime_info()
    found = {{"name": info.app_name, "version": info.app_version, "build": info.build}}
    found["module"] = importlib.import_module(PLUGIN).VALUE
    print("a printed line")
    with multiprocessing.Pool(2) as pool:
        found["workers"] = pool.map(work, [1, 2])
    found["installed"] = pyapp_api.add_packages("{PACKAGE}")
    found["package"] = importlib.import_module("{PACKAGE}").__name__
    return found


def use_package_again():
    with multiprocessing.Pool(1) as pool:
        found = {{"worker": pool.map(package_in_worker, [0])[0], "size": pyapp_api.added_packages_size() > 0}}
    found["deleted"] = pyapp_api.delete_added_packages()
    return {{**found, "left": pyapp_api.added_packages_size()}}


def observe(window, predicate, seconds):
    deadline = time.monotonic() + seconds
    while not predicate() and time.monotonic() < deadline:
        window.update()
        time.sleep(0.05)
    return bool(predicate())


def shows_project_icon(hwnd):
    import pyapp_build
    from pyapp.DONT_CHANGE.scripts.desktop.app_window_settings import _load_icon, _render, _window_icon

    icon = _window_icon(hwnd)
    project_icon = str(Path(pyapp_build.__file__).with_name("app.ico"))
    return bool(icon) and _render(icon) == _render(_load_icon(project_icon, 11, 12))  # SM_C?ICON


def window_probe(result, check_tray):
    import ctypes
    from ctypes import wintypes
    import tkinter as tk

    from pyapp.DONT_CHANGE.scripts.app_api_support import own_gui_window

    window = tk.Tk()
    window.update()
    user = ctypes.WinDLL("user32")
    hwnd = wintypes.HWND(own_gui_window())
    from pyapp.DONT_CHANGE.scripts.desktop.app_window_settings import _window_title

    titled = observe(window, lambda: _window_title(hwnd) == os.environ["PROGRAM_NAME"], 4)
    window.title("Compiled window probe")
    with_icon = observe(window, lambda: shows_project_icon(hwnd), 4)
    if check_tray:
        started = pyapp_api.minimize_to_tray(notify=False)
        hidden = started and observe(window, lambda: not user.IsWindowVisible(hwnd), 4)
        window.destroy()
        return {{"started": started, "hidden_in_tray": hidden}}

    presses = []

    def allow_close():
        presses.append("close")
        return len(presses) > 1

    closed = []
    window.protocol("WM_DELETE_WINDOW", lambda: closed.append(True))
    if not pyapp_api.on_close(allow_close):
        raise RuntimeError("The EXE close callback could not be installed.")
    window.iconify()
    if not observe(window, lambda: user.IsIconic(hwnd), 4):
        raise RuntimeError("The probe window could not minimize.")
    forwarded = []
    if not pyapp_api.on_new_start(lambda args, folder: forwarded.append([args, folder])):
        raise RuntimeError("The EXE could not register for forwarded starts.")
    result.with_suffix(".ready").touch()
    checked = result.with_suffix(".checked")
    restored = observe(window, lambda: checked.exists() and not user.IsIconic(hwnd) and forwarded, {RUN_TIMEOUT_SECONDS + 30})
    user.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE, as if the user clicked X
    vetoed = observe(window, lambda: len(presses) == 1, 4) and not closed
    user.PostMessageW(hwnd, 0x0010, 0, 0)
    accepted = observe(window, lambda: closed, 4)
    window.destroy()
    return {{"restored": restored, "vetoed": vetoed, "closed": accepted, "titled": titled, "with_icon": with_icon, "forwarded": forwarded}}


def main():
    task = os.environ["EXE_PROBE_TEST"]
    result = Path(os.environ["EXE_PROBE_RESULT"])
    found = {{}}
    if task == "parity restart":
        marker = result.with_suffix(".restarting")
        if not marker.exists():
            marker.write_text(json.dumps({{"arguments": sys.argv[1:], "directory": os.getcwd()}}), encoding="utf-8")
            sys.argv[1:] = ["changed after startup"]
            os.chdir(result.parent / "program")
            pyapp_api.restart()
            raise RuntimeError("restart returned")
        found = {{"arguments": sys.argv[1:], "directory": os.getcwd()}}
    elif task in ("parity focus", "parity tray"):
        found = window_probe(result, task == "parity tray")
    elif task == "parity duplicate":
        found = {{"duplicate ran": True}}
    elif task == "parity launch":
        found = {{
            "args": sys.argv[1:],
            "environment": os.environ.get("EXE_PROBE_CONFIG"),
            "name": os.environ.get("PROGRAM_NAME"),
        }}
    elif task == "parity stop":
        import tkinter as tk

        from pyapp_build import STOP_REQUEST

        window = tk.Tk()
        window.title("Compiled Stop probe")
        window.protocol("WM_DELETE_WINDOW", window.destroy)

        def cleanup():
            result.with_suffix(".cleanup").touch()
            pyapp_api.shutdown_complete()

        pyapp_api.on_shutdown_requested(cleanup)
        pyapp_api.on_stop(lambda: result.with_suffix(".stopped").touch())
        result.with_suffix(".ready").write_text(STOP_REQUEST, encoding="utf-8")
        window.mainloop()
        found = {{"closed": True}}
    elif task == "parity reload":
        settings = importlib.import_module("settings")
        path = Path(settings.__file__)
        initial = path.read_bytes()
        changed = threading.Event()
        if not pyapp_api.on_settings_changed(changed.set):
            raise RuntimeError("settings watcher did not start")
        try:
            path.write_bytes(initial.replace(b"installed", b"refreshed"))
            if not changed.wait(8):
                raise RuntimeError("settings watcher did not report the save")
            found = {{"value": settings.PROBE_VALUE}}
        finally:
            path.write_bytes(initial)
    elif task.startswith("parity "):
        state = pyapp_api.open_user_state()
        settings = importlib.import_module("settings")
        found = {{
            "settings": str(Path(settings.__file__).resolve()),
            "setting": settings.PROBE_VALUE,
            "profile": str(state.path.resolve()),
            "geometry": state.values.get("geometry"),
            "launcher": pyapp_api.launched(),
        }}
        if task == "parity save":
            state.values["geometry"] = "480x240+10+20"
            state.save()
    elif task == "features":
        found = use_features()
    elif task == "package":
        found = use_package_again()
    elif task == "error":
        raise RuntimeError("an error on purpose")
    elif task == "crash":
        import faulthandler

        faulthandler._sigsegv()
    elif task == "next start":
        time.sleep(10)  # the message comes while the program runs
    elif task == "uninstall":
        found = {{"agreed": pyapp_api.uninstall([os.environ["EXE_PROBE_SETTINGS"]])}}
    staging = result.with_suffix(".tmp")
    staging.write_text(json.dumps(found), encoding="utf-8")
    staging.replace(result)


if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
'''
REPO_START = """import json
import subprocess
import sys
from types import SimpleNamespace

from pyapp.DONT_CHANGE.scripts.actions import start_program
from pyapp.DONT_CHANGE.scripts.standalone.processes import terminate_tree

# Use the interpreter that already runs the test. The probe itself needs no extra packages.
start_program.ensure_environment = lambda **kwargs: SimpleNamespace(exe=sys.executable, flags=())
acknowledge = start_program.wait_for_watchdog


def wait(child, run_dir, mode, until_window=False):
    code = acknowledge(child, run_dir, mode, until_window)
    try:
        child.wait(timeout=90)
        result = run_dir / 'result.json'
        outcome = json.loads(result.read_text(encoding="utf-8")) if result.is_file() else {}
        if status := outcome.get("wrapper_exit_code"):
            print(outcome.get("summary", ""))
            return status
        return code
    except subprocess.TimeoutExpired:
        terminate_tree(child.pid)
        raise


start_program.wait_for_watchdog = wait
raise SystemExit(start_program.main())
"""
FIRST_BUTTON = 1000  # first button in text_dialog.py


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("compilers", nargs="*", help="pyinstaller, nuitka (default: both)")
    parser.add_argument(
        "--parity-only",
        action="store_true",
        help="check settings, profiles and window lifecycle without the other checks",
    )
    arguments = parser.parse_args(argv)
    compilers = arguments.compilers or list(PRESETS)
    unknown = [name for name in compilers if name not in PRESETS]
    if unknown:
        parser.error(f"unknown compiler: {', '.join(unknown)}")
    _ui.heading("Test compiled apps")
    _ui.fields([("Compilers", ", ".join(compilers)), ("Python", VENV_PYTHON)])
    if not VENV_PYTHON.is_file():
        _ui.error("The app's environment is missing. Run Setup first.")
        return 2
    results: List[Tuple[str, str, str]] = []
    for backend in compilers:
        with tempfile.TemporaryDirectory(prefix="pyapp_exe_") as folder:
            # Unique: the package installer and uninstaller use AppData and the Recycle Bin.
            name = f"PyApp exe test {uuid.uuid4().hex[:8]}"
            app = _App(name, Path(folder).resolve(), backend)
            try:
                _ui.step(f"Building with {compile_presets.BACKENDS[backend][1]} ...")
                _build(app, backend)
                results += [(backend, check, result) for check, result in _check(app, arguments.parity_only)]
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                results.append((backend, "build", f"failed: {error}"))
            finally:
                app.clean_up()
    _ui.heading("Result")
    _ui.table(
        ("compiler", "check", "result"),
        [(backend, title, _ui.check_result(result)) for backend, title, result in results],
    )
    _ui.blank_line()
    if any(result != "passed" for _, _, result in results):
        _ui.error("Compiled apps do not work as documented.")
        return 1
    if arguments.parity_only:
        _ui.success("Settings, GUI profile and compiled lifecycle checks passed.")
    else:
        _ui.success("Compiled apps work with both compilers." if len(compilers) > 1 else "Compiled apps work.")
    return 0


# --- Private helpers ---


class _App:
    """The program under test and the places it writes to."""

    def __init__(self, name: str, work: Path, backend: str) -> None:
        self.name, self.work, self.backend = name, work, backend
        self.program = work / "program" / f"{name}.exe"
        self.source = work / "app"
        self.local = work / "AppData" / name
        self.documents = work / "installed"
        self.settings = self.local / "settings.json"
        self.measurement = self.documents / "measurement.txt"

    def run(
        self,
        task: str,
        dialogs: Sequence[Tuple[str, Optional[int]]] = (),
        *,
        repository: bool = False,
        arguments: Sequence[str] = (),
    ) -> Tuple[int, Dict[str, object], List[str]]:
        """Start it and answer the given dialogs in order. None dismisses a notification window.

        Returns the exit code, what the program found and the texts of the dialogs.
        """
        result = self.work / f"{task}.json"
        result.unlink(missing_ok=True)
        process = self.start(task, result, repository=repository, arguments=arguments)
        end = time.monotonic() + RUN_TIMEOUT_SECONDS
        waiting = list(dialogs)
        texts: List[str] = []
        try:
            while waiting or process.poll() is None:
                # The uninstall helper opens its final dialog after the original process exits.
                if waiting and not texts and process.poll() is not None:
                    raise RuntimeError(
                        f"{task}: exited with code {process.returncode} before showing {waiting[0][0]!r}"
                    )
                if time.monotonic() > end:
                    missing = f'the window "{waiting[0][0]}" did not open' if waiting else "the program did not end"
                    raise RuntimeError(f"{missing} within {RUN_TIMEOUT_SECONDS} s")
                if task.startswith("parity "):
                    fatal = _find_window(self.name)
                    if fatal:
                        problem = _window_text(fatal)
                        _click(fatal, FIRST_BUTTON)
                        raise RuntimeError(f"{task}: {problem}")
                window = _find_window(waiting[0][0]) if waiting else 0
                if window:
                    texts.append(_window_text(window))
                    _click(window, waiting.pop(0)[1])
                elif not waiting or waiting[0][0] != f"{self.name} \u2014 Settings":
                    conflict = _find_window(f"{self.name} \u2014 Settings")
                    if conflict:
                        raise RuntimeError(f"{task}: unexpected storage prompt: {_window_text(conflict)}")
                time.sleep(0.2)
        finally:
            if process.poll() is None:
                terminate_tree(process.pid)
        found = json.loads(result.read_text(encoding="utf-8")) if result.is_file() else {}
        return process.returncode, found, texts

    def start(
        self, task: str, result: Path, *, repository: bool = False, arguments: Sequence[str] = ()
    ) -> subprocess.Popen[bytes]:
        system = str(Path(os.environ["SYSTEMROOT"], "System32"))
        env = {**os.environ, "PATH": system, "EXE_PROBE_TEST": task, "EXE_PROBE_RESULT": str(result)}
        env.update(EXE_PROBE_SETTINGS=str(self.settings), LOCALAPPDATA=str(self.local.parent))
        env = {key: value for key, value in env.items() if not key.upper().startswith(("PYTHON", "VIRTUAL_ENV"))}
        command = [str(self.program)]
        if repository:
            command = [str(VENV_PYTHON), "-B", str(self.source / "parity_start.py"), ""]
            env.update(PYAPP_LAUNCH_MODE="no_terminal", PYAPP_BATCH_ARGUMENTS="1")
        return subprocess.Popen([*command, *arguments], env=env, cwd=self.work)  # noqa: S603 - test fixture

    def clean_up(self) -> None:
        for folder in (self.local, self.documents, Path(tempfile.gettempdir(), f"uninstall {self.name}")):
            for _ in range(20):
                shutil.rmtree(str(folder), ignore_errors=True)
                if not folder.exists():
                    break
                time.sleep(0.5)  # the program's last process is still ending
        for drive in {self.work.drive, self.local.drive, self.documents.drive}:
            _empty_recycle_bin(drive, self.name)


def _build(app: _App, backend: str) -> None:
    source = app.source
    (source / "plugins").mkdir(parents=True)
    copy_launcher(source)
    main_script = source / "main.py"
    launcher = source / "pyapp" / "DONT_CHANGE"
    data = launcher / "data"
    data.mkdir()
    shutil.copyfile(DONT_CHANGE_DIR / "data" / "developer_settings_default.py", data / "developer_settings_default.py")
    (source / "parity_start.py").write_text(REPO_START, encoding="utf-8")
    (source / "pyapp" / "developer_settings.py").write_text(
        f"program_name = {app.name!r}\napp_version = {VERSION!r}\n"
        f"user_state_id = {app.name!r}\nuser_data_folder = {str(app.documents)!r}\n"
        "user_state_mode = 'prompt_installed'\nuser_settings_path = '../settings.py'\n"
        "show_splash_screen_for_no_terminal_start = False\n"
        "main_args = ['configured argument']\nmain_environment = {'EXE_PROBE_CONFIG': 'from settings'}\n"
        "enable_log_for_no_terminal_start = False\nenable_crash_log = False\non_failure = [\x27close\x27]\n",
        encoding="utf-8",
    )
    main_script.write_text(MAIN, encoding="utf-8")
    (source / "plugins" / "__init__.py").touch()
    (source / "plugins" / "by_name.py").write_text('VALUE = "loaded by name"\n', encoding="utf-8")
    build = compile_presets.load_options(PRESETS[backend], None, None, config=app.work / "no_settings.json")
    output, package = app.work / "output", app.work / "parts"
    package.mkdir()
    python = str(VENV_PYTHON)
    versions = [f"{name}=={version}" for name, version in sorted(compilation.installed_packages(python).items())]
    from types import SimpleNamespace

    settings = SimpleNamespace(
        program_name=app.name,
        app_version=VERSION,
        github_repository="",
        user_data_folder=str(app.documents),
        user_state_id=app.name,
        main_args=["configured argument"],
        main_environment={"EXE_PROBE_CONFIG": "from settings"},
        instance_policy="focus",
    )
    recovery = source / "recover.py"
    recovery.write_text(
        "import os, sys\nfrom pathlib import Path\n"
        "Path(os.environ['EXE_PROBE_RESULT']).with_suffix('.recovered').write_text(sys.argv[-1])\n",
        encoding="utf-8",
    )
    parts = build_parts.parts_for(settings, "no_terminal", jump_list=False, compiler=backend)._replace(
        splash=True,
        built_with=versions,
        user_settings_file=source / "settings.py",
        recovery_script=recovery,
        entries=(("Licenses", "folder", build_jump_list.LICENSES_TARGET, ""),),
    )
    with compilation.temporary_compiler(python, backend, fallback_dir=app.work) as env:
        extra = [
            *build.extra_args,
            *(
                OPTIONS[backend] + name
                for name in named_modules(main_script, [main_script, *source.glob("plugins/*.py")])
            ),
        ]
        extra += build_parts.add_to_build(parts, package, python, backend, env, extra)
        if backend == "nuitka":
            extra += ["--assume-yes-for-downloads", "--jobs=2", "--enable-plugin=tk-inter"]
        command = compilation.build_command(
            python, main_script, False, extra, output, backend, build_parts.file_name(app.name)
        )
        # The app's Python runs the compiler with the preset's options.
        built = subprocess.run(  # noqa: S603
            command,
            cwd=source,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
    _ui.info("\n".join(built.stdout.decode("utf-8", "replace").splitlines()))
    programs = [path for path in compilation.built_programs(output) if path.name == app.program.name]
    if built.returncode or not programs:
        raise RuntimeError(f"the build failed (exit code {built.returncode})")
    app.program.parent.mkdir()
    # Nuitka leaves the folder a single file was made from beside it: the outer one is the result.
    shutil.copyfile(str(min(programs, key=lambda path: len(path.parts))), str(app.program))


def _check(app: _App, parity_only: bool) -> List[Tuple[str, str]]:
    """Every check in order, also after a failed one: (what, "passed" or the problem)."""
    checks: Tuple[Tuple[str, Callable[[_App], None]], ...] = (
        ("settings, profile, focus and restart", _check_parity),
        ("details, module, workers, install", _check_features),
        ("installed package, delete it", _check_package),
        ("message after a Python error", _check_error),
        ("message after a crash", _check_crash),
        ("uninstall", _check_uninstall),
    )
    results = []
    for title, check in checks[:1] if parity_only else checks:
        _ui.step(title)
        try:
            check(app)
            results.append((title, "passed"))
        except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as error:
            results.append((title, f"failed: {error}"))
    return results


def _check_parity(app: _App) -> None:
    app.documents.mkdir()
    installed = app.documents / "settings.py"
    installed.write_text("PROBE_VALUE = 'installed'\n", encoding="utf-8")
    code, saved, _ = app.run("parity save", repository=True)
    _expect("repo exit code", code, 0)
    _expect(
        "repo settings and profile",
        saved,
        {
            "settings": str(installed.resolve()),
            "setting": "installed",
            "profile": str(app.documents / "gui-state.json"),
            "geometry": None,
            "launcher": True,
        },
    )
    code, found, _ = app.run("parity restore")
    _expect("EXE exit code", code, 0)
    _expect("EXE settings and profile", found, {**saved, "launcher": False, "geometry": "480x240+10+20"})

    for repository in (True, False):
        code, launch, _ = app.run("parity launch", repository=repository, arguments=["extra"])
        _expect("launch exit code", code, 0)
        _expect(
            "launch arguments and environment",
            launch,
            {"args": ["configured argument", "extra"], "environment": "from settings", "name": app.name},
        )
        code, changed, _ = app.run("parity reload", repository=repository)
        _expect("settings reload exit code", code, 0)
        _expect("settings reloaded in the running process", changed, {"value": "refreshed"})
    _check_focus_and_restart(app)
    _check_stop(app)

    # Each launch has its own portable copy. Give both copies a different profile and settings.
    title = f"{app.name} \u2014 Settings"
    for repository, folder in ((True, app.source), (False, app.program.parent)):
        portable = folder / "settings.py"
        portable.write_text("PROBE_VALUE = 'portable'\n", encoding="utf-8")
        generated = folder / ("pyapp/generated" if repository else "generated")
        paths = locations(app.name, "portable", generated, app.documents)
        local = open_state(paths, 1, VERSION, None, None, lambda *_: 1)
        local.values["geometry"] = "640x320+20+40"
        local.save()
        try:
            code, found, texts = app.run("parity local", [(title, FIRST_BUTTON + 1)], repository=repository)
            _expect("conflict exit code", code, 0)
            _expect("conflict title and content", "GUI state:" in texts[0], True)
            _expect("selected settings path", found.get("settings"), str(portable.resolve()))
            _expect("selected settings value", found.get("setting"), "portable")
            _expect("selected GUI state", found.get("geometry"), "640x320+20+40")
        finally:
            portable.unlink(missing_ok=True)
            paths.portable_file.unlink(missing_ok=True)


def _check_focus_and_restart(app: _App) -> None:
    result = app.work / "focus.json"
    first = app.start("parity focus", result)
    try:
        _wait_for_file(result.with_suffix(".ready"))
        code, duplicate, _ = app.run("parity duplicate", arguments=["file to open"])
        _expect("duplicate exit code", code, 0)
        _expect("duplicate skipped main", duplicate, {})
        result.with_suffix(".checked").touch()
        _expect("first instance exit code", first.wait(timeout=20), 0)
        found = json.loads(result.read_text(encoding="utf-8"))
        _expect("first instance restored", found["restored"], True)
        _expect("default GUI named after app", found["titled"], True)
        _expect("default GUI has the project's icon", found["with_icon"], True)
        _expect("second start forwarded", found["forwarded"], [[["file to open"], str(app.work)]])
        _expect("first close vetoed", found["vetoed"], True)
        _expect("second close accepted", found["closed"], True)
    finally:
        if first.poll() is None:
            terminate_tree(first.pid)

    code, tray, _ = app.run("parity tray")
    _expect("tray exit code", code, 0)
    _expect("tray controller started", tray.get("started"), True)
    _ui.info(
        "Verified the native tray transition."
        if tray.get("hidden_in_tray")
        else "The tray controller started. Explorer did not hide the window in this session."
    )

    arguments = ["", "with spaces", 'with "quotes"', "trail\\", "& literal"]
    result = app.work / "parity restart.json"
    code, _, _ = app.run("parity restart", arguments=arguments)
    _expect("original process exit code", code, 0)
    _wait_for_file(result)
    original = json.loads(result.with_suffix(".restarting").read_text(encoding="utf-8"))
    arguments = ["configured argument", *arguments]
    if app.backend == "nuitka" and original["arguments"] == [arguments[0], *arguments[2:]]:
        _ui.warn("The Nuitka one-file bootloader dropped the empty argument before Python started.")
    else:
        _expect("original command line", original["arguments"], arguments)
    _expect("original directory", original["directory"], str(app.work))
    _expect(
        "restored command line and directory",
        json.loads(result.read_text(encoding="utf-8")),
        original,
    )


def _wait_for_file(path: Path) -> None:
    until = time.monotonic() + 30
    while not path.is_file() and time.monotonic() < until:
        time.sleep(0.1)
    if not path.is_file():
        raise RuntimeError(f"The probe did not create {path.name}.")


def _check_stop(app: _App) -> None:
    result = app.work / "stop.json"
    process = app.start("parity stop", result)
    try:
        ready = result.with_suffix(".ready")
        _wait_for_file(ready)
        request = Path(ready.read_text(encoding="utf-8"))
        request.write_text("cleanup", encoding="utf-8")
        _wait_for_file(request.with_name("shutdown-done"))
        _expect("cooperative cleanup ran", result.with_suffix(".cleanup").is_file(), True)
        request.write_text("stop", encoding="utf-8")
        _expect("compiled Stop exit code", process.wait(timeout=20), 0)
        _expect("on_stop ran", result.with_suffix(".stopped").is_file(), True)
        _expect("window closed on Stop", json.loads(result.read_text(encoding="utf-8")), {"closed": True})
    finally:
        if process.poll() is None:
            terminate_tree(process.pid)


def _check_features(app: _App) -> None:
    folder = app.documents / LOGS
    previous_logs = set(folder.glob("*.txt"))
    code, found, _ = app.run("features")
    _expect("exit code", code, 0)
    expected = {"name": app.name, "version": VERSION, "module": "loaded by name", "workers": [2, 4]}
    for key, value in {**expected, "installed": True, "package": PACKAGE}.items():
        _expect(key, found.get(key), value)
    logs = [path.read_text(encoding="utf-8") for path in set(folder.glob("*.txt")) - previous_logs]
    _expect("number of logs", len(logs), 1)  # workers write none
    _expect("the print is in the log", "a printed line" in logs[0], True)
    licenses = (app.documents / "licenses.txt").read_text(encoding="utf-8")
    _expect("first line of licenses.txt", licenses.startswith(f"{app.name} {VERSION} ("), True)


def _check_package(app: _App) -> None:
    code, found, _ = app.run("package")
    _expect("exit code", code, 0)
    _expect("package", found, {"worker": PACKAGE, "size": True, "deleted": "deleted", "left": 0})


def _check_error(app: _App) -> None:
    close = 2  # follows Open the crash log and Copy traceback
    code, _, texts = app.run("error", [(app.name, FIRST_BUTTON + close)])
    _expect("the program failed", code != 0, True)
    _expect("the message names the error", "an error on purpose" in texts[0], True)
    logs = list((app.documents / CRASH_LOGS).glob("*.txt"))
    _expect("crash logs", len(logs), 1)
    _expect("the crash log has the traceback", "Traceback" in logs[0].read_text(encoding="utf-8"), True)


def _check_crash(app: _App) -> None:
    code, _, _ = app.run("crash")
    _expect("the program crashed", code != 0, True)
    recovered = app.work / "crash.recovered"
    try:
        _wait_for_file(recovered)
    except RuntimeError as error:
        logs = (app.local.parent / "PyApp" / "recovery" / app.name).glob("*.log")
        details = "\n".join(log.read_text(encoding="utf-8") for log in logs)
        raise RuntimeError(f"Recovery did not finish after exit code {code}. {details}") from error
    _expect("the recovery script received the crash argument", recovered.read_text(), "crashed")
    # The interpreter could show nothing then, so the next start does.
    _, _, texts = app.run("next start", [(app.name, FIRST_BUTTON + 2)])
    _expect("the next start tells about it", "stopped unexpectedly" in texts[0], True)


def _check_uninstall(app: _App) -> None:
    app.local.mkdir(exist_ok=True)
    for path in (app.settings, app.measurement):
        path.write_text("{}", encoding="utf-8")
    title = f"Uninstall {app.name}"
    agree, refuse = FIRST_BUTTON, FIRST_BUTTON + 1
    _, found, _ = app.run("uninstall", [(title, refuse)])
    _expect("answer after Cancel", found, {"agreed": False})
    _expect("the program is still there", app.program.exists(), True)
    _, found, texts = app.run("uninstall", [(title, agree), (title, None)])
    _expect("answer after Uninstall", found, {"agreed": True})
    _expect("uninstall completion message", f"{app.name} was uninstalled." in texts[1], True)
    for path in (app.program, app.settings, app.documents / LOGS):
        _expect(f"the question names {path.name}", str(path) in texts[0], True)
        _expect(f"{path.name} still exists", path.exists(), False)
    _expect("the folder in AppData still exists", app.local.exists(), False)
    _expect("the person's own file is still there", app.measurement.exists(), True)


def _expect(what: str, found: object, expected: object) -> None:
    if found != expected:
        raise RuntimeError(f"{what}: {found!r} instead of {expected!r}")


def _find_window(title: str) -> int:
    """The dialog with this title, once its text is there; 0 without one."""
    user = ctypes.WinDLL("user32")
    user.FindWindowW.restype = wintypes.HWND
    dialog = "#32770"
    return user.FindWindowW(dialog, title) or 0


def _window_text(window: int) -> str:
    """The texts of all controls in a dialog."""
    time.sleep(0.5)  # it fills in its text after opening
    user = ctypes.WinDLL("user32")
    texts: List[str] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def visit(control: int, _data: int) -> bool:
        get_text, size = 0xD, 10000
        text = ctypes.create_unicode_buffer(size)
        user.SendMessageW(wintypes.HWND(control), get_text, size, text)
        texts.append(text.value)
        return True

    user.EnumChildWindows(wintypes.HWND(window), visit, 0)
    return "\n".join(texts)


def _click(window: int, button: Optional[int]) -> None:
    user = ctypes.WinDLL("user32")
    handle = wintypes.HWND(window)
    if button is None:
        message, value, action = 0x10, 0, "dismissing the notification"  # WM_CLOSE
    else:
        user.GetDlgItem.argtypes = [wintypes.HWND, ctypes.c_int]
        user.GetDlgItem.restype = wintypes.HWND
        if not user.GetDlgItem(handle, button):
            raise RuntimeError(f"The dialog does not have button {button}.")
        message, value, action = 0x111, button, f"clicking button {button}"  # WM_COMMAND
    if not user.PostMessageW(handle, message, value, 0):
        raise RuntimeError(f"Windows rejected the request for {action}.")
    end = time.monotonic() + 10
    while user.IsWindow(handle) and time.monotonic() < end:
        time.sleep(0.1)  # the next dialog can have the same title
    if user.IsWindow(handle):
        raise RuntimeError(f"The dialog stayed open after {action}.")


def _empty_recycle_bin(drive: str, name: str) -> None:
    """Delete what came from this test: Windows keeps the original path in $I..., the content in $R...."""
    for info in Path(f"{drive}\\$Recycle.Bin").glob("S-*/$I*"):
        with contextlib.suppress(OSError):
            if name.encode("utf-16-le") not in info.read_bytes():
                continue
            content = info.with_name("$R" + info.name[2:])
            if content.is_dir():
                shutil.rmtree(str(content))
            else:
                content.unlink()
            info.unlink()


if __name__ == "__main__":
    raise SystemExit(_ui.run(main))
