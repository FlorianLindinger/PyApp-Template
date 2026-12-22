"""What a build gets from the launcher: logs, the splash screen, license texts and the taskbar menu.

A compiled app runs without the launcher, so these parts come as a small package (PACKAGE) that the
program starts before its main script. The parts themselves are in scripts/standalone.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Dict, List, NamedTuple, Optional, Sequence, Union

from pyapp.DONT_CHANGE import pyapp_settings as paths
from pyapp.DONT_CHANGE.scripts.app_data import settings_defaults, settings_file
from pyapp.DONT_CHANGE.scripts.console_tools import print_info, print_warn
from pyapp.DONT_CHANGE.scripts.dev_tools.build_jump_list import (
    DATA_FOLDER,
    LICENSES,
    LICENSES_TARGET,
    SETTINGS_TARGET,
    SYSTEM,
    menu_entries,
)
from pyapp.DONT_CHANGE.scripts.standalone.app_jump_list import Entry
from pyapp.DONT_CHANGE.scripts.standalone.file_tools import sanitize_filename

PACKAGE = "pyapp_build"
BROWSER_CHILD = "PYAPP_COMPILED_BROWSER_CHILD"
# Own splash screens in extra_args win.
SPLASH_OPTIONS = {"nuitka": "--onefile-windows-splash-screen-image", "pyinstaller": "--splash"}

START_CODE = f"""try:
    import {PACKAGE}
    {PACKAGE}.start()
except Exception:
    pass
"""
NUITKA_START_CODE = f"""try:
    import {PACKAGE}
    {PACKAGE}.start()
except SystemExit as error:
    # Nuitka can continue to the main module after an exception in a pre-load hook.
    import os

    os._exit(error.code if isinstance(error.code, int) else int(error.code is not None))
except Exception:
    pass
"""
PACKAGE_CODE = '''"""Started before the main script of this program; written by PyApp-Template's compile-app."""

import os
import shutil
import sys
from pathlib import Path

NAME = {name!r}
INFO = {info!r}  # read by pyapp_api
SETTINGS_NAME = {settings_name!r}
SETTINGS_CONTENTS = {settings_contents!r}
FOLDER = Path()
DATA_MODE = ""
SETTINGS_PATH = ""
LOG_DIR = CRASH_LOG_DIR = LOG_FILE = ""
START_ARGS = ()
START_DIR = ""
STOP_REQUEST = ""
FORWARD_FOLDER = None
MAIN_ARGS = {main_args!r}
MAIN_ENVIRONMENT = {main_environment!r}


def start():
    global FOLDER, DATA_MODE, SETTINGS_PATH, START_ARGS, START_DIR, STOP_REQUEST, FORWARD_FOLDER
    worker = "--multiprocessing-fork" in sys.argv
    if not worker:
        if "PYAPP_UNINSTALL" in os.environ:
            _finish_uninstall()
{browser_start}
        START_ARGS, START_DIR = tuple(sys.argv[1:]), os.getcwd()
    os.environ.update(MAIN_ENVIRONMENT)
    os.environ.update(PROGRAM_NAME=NAME, APP_VERSION={version!r})
    if not worker and (getattr(sys, "frozen", False) or "__compiled__" in globals()):
        from pyapp.DONT_CHANGE.scripts.compiled_lifecycle import start as start_lifecycle

        try:
            if {has_recovery!r}:
                from pyapp.DONT_CHANGE.scripts.compiled_lifecycle import supervise_recovery
                from .app_splash import start as close_splash

                supervise_recovery(
                    program_file(), Path(__file__).with_name("crash_recovery.txt"), {folder!r}, MAIN_ARGS,
                    lambda: close_splash(0),
                )
            STOP_REQUEST, FORWARD_FOLDER = start_lifecycle(program_file(), NAME, {instance_policy!r}, {stop_timeout!r})
        except (OSError, RuntimeError) as error:
            from .text_dialog import show

            show(NAME, str(error), ("Close",))
            raise SystemExit(1) from error
        os.environ.pop({browser_child!r}, None)
        sys.argv[1:1] = MAIN_ARGS
        os.environ["START_DIR"] = START_DIR
    try:
        _packages()  # worker processes need them too
    except Exception:
        pass
    from .settings_module import use_settings_file
    from .user_state import PROMPT_MODES, UserStateCancelled, data_storage, installed_directory, locations, seed_file

    installed = installed_directory(NAME, INFO["user_data_folder"])
    portable = user_state_root()
    generated = portable / "generated"
    settings_files = (portable / SETTINGS_NAME, installed / SETTINGS_NAME) if SETTINGS_NAME else None
    log_folders = (
        (portable / "logs", portable / "crash logs"),
        (installed / "logs", installed / "crash logs"),
    ) if {logs!r} else ((), ())
    mode = INFO["user_state_mode"]
    worker_mode = os.environ.get("PYAPP_BUILD_DATA_MODE", "") if worker else ""
    if worker_mode in ("installed", "portable"):
        mode = worker_mode
    try:
        storage = data_storage(
            locations(INFO["user_state_id"] or NAME, mode, generated, installed, app_name=NAME),
            interactive=not worker, settings_files=settings_files, compare_profiles=bool(INFO["user_state_id"]),
            log_folders=log_folders, default_settings=SETTINGS_CONTENTS,
        )
    except UserStateCancelled:
        raise SystemExit(0) from None
    DATA_MODE = storage.mode
    if DATA_MODE in PROMPT_MODES:
        DATA_MODE = "portable" if DATA_MODE == "prompt_portable" else "installed"
    os.environ["PYAPP_BUILD_DATA_MODE"] = DATA_MODE
    FOLDER = installed if DATA_MODE == "installed" else portable
    if settings_files is not None:
        settings, other = settings_files if DATA_MODE == "portable" else tuple(reversed(settings_files))
        if not settings.exists():
            contents = other.read_bytes() if INFO["user_state_mode"] in PROMPT_MODES and other.is_file() else SETTINGS_CONTENTS
            if contents is not None:
                seed_file(settings, contents)
        SETTINGS_PATH = str(settings)
        use_settings_file(settings)
    if worker:
        return
    os.environ.update(USER_SETTINGS_PATH=SETTINGS_PATH, PROJECT_DIR=str(portable))
    for part in (_logs, _record_fault, _splash, _windows, _menu, _updates):
        try:
            part()
        except Exception:  # an extra must not stop the program
            pass
    os.environ.update(LOG_DIR=LOG_DIR, CRASH_LOG_DIR=CRASH_LOG_DIR, LOG_PATH=LOG_FILE)


def _record_fault():
    if {has_recovery!r}:
        from pyapp.DONT_CHANGE.scripts.compiled_lifecycle import record_fault_location

        record_fault_location(LOG_FILE)


def _windows():
    if not STOP_REQUEST:
        from .app_icon import start

        start()
        return
    from pyapp.DONT_CHANGE.scripts.compiled_lifecycle import manage_windows, watch_stop
    from pyapp.DONT_CHANGE.scripts.desktop.app_stop import (
        install_keyboard_interrupt_policy, install_windows_stop_handlers, run_stop_callbacks,
    )

    window_options = {window_settings!r}
    if window_options:
        manage_windows(
            NAME, window_options, {launch_mode!r}, Path(__file__).with_name("app.ico"),
            FOLDER / "window-placement.json", STOP_REQUEST,
        )
    else:
        from .app_icon import start

        start()
    install_keyboard_interrupt_policy({interrupt_action!r}, NAME, STOP_REQUEST, on_interrupt=run_stop_callbacks)
    watch_stop(STOP_REQUEST, run_stop_callbacks)
    install_windows_stop_handlers(run_stop_callbacks)


def uninstall(places):
    """pyapp_api.uninstall: the program's files and the given ones."""
    from .app_uninstall import uninstall as ask

    local = Path(os.environ["LOCALAPPDATA"], {folder!r})
    own = [*local.glob("packages*"), local / "update_check.json"]
    own += [FOLDER / name for name in ("logs", "crash logs", {licenses!r})]
    return ask(NAME, [*own, *places], [local, FOLDER], True)


def program_file():
    from .app_uninstall import program_path

    return program_path().resolve()


def user_state_root():
    return program_file().parent


def restart():
    from pyapp.DONT_CHANGE.scripts.compiled_lifecycle import restart as relaunch

    relaunch(program_file(), START_ARGS, START_DIR)


def _finish_uninstall():
    from .app_splash import start as close_splash
    from .app_uninstall import finish

    close_splash(0)
    finish(NAME)


def _packages():
    from .app_packages import start

    start(str(Path(os.environ["LOCALAPPDATA"], {folder!r}, "packages")), {built_with!r})


def _logs():
    global LOG_DIR, CRASH_LOG_DIR, LOG_FILE
    if {logs!r}:
        from .app_logs import CRASH_LOGS, LOGS, start

        LOG_DIR, CRASH_LOG_DIR = str(FOLDER / LOGS), str(FOLDER / CRASH_LOGS)
        log = start(NAME, str(FOLDER), {version!r}, console={console!r}, report_url={report_url!r}, build={build!r})
        LOG_FILE = str(log) if log is not None else ""


def _updates():
    if {update_repository!r}:
        from .app_update_hint import start

        state = Path(os.environ["LOCALAPPDATA"], {folder!r}, "update_check.json")
        start(NAME, {version!r}, {update_repository!r}, str(state))


def _splash():
    from .app_splash import start

    start()


def _license_path():
    source = Path(__file__).with_name({licenses!r})
    if not source.is_file():
        return None
    # The taskbar entry can be opened after the temporary files are gone.
    target = FOLDER / {licenses!r}
    if not target.is_file() or source.read_bytes() != target.read_bytes():
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return target


def _menu():
    from urllib.parse import quote

    from .app_jump_list import start
    from .app_logs import system_line

    texts = {{{marker!r}: str(FOLDER), {system!r}: quote(system_line(NAME, {version!r}, {build!r}))}}
    entries = []
    for title, kind, address, icon in {entries!r}:
        if address == {settings_target!r}:
            if not SETTINGS_PATH or not Path(SETTINGS_PATH).is_file():
                continue
            address = SETTINGS_PATH
        elif address == {licenses_target!r}:
            try:
                license_path = _license_path()
            except OSError:
                license_path = None
            if license_path is None:
                continue
            address = str(license_path)
        else:
            for marker, text in texts.items():
                address = address.replace(marker, text)
        if kind != "separator" or (entries and entries[-1][1] != "separator"):
            entries.append((title, kind, address, icon))
    if entries and entries[-1][1] == "separator":
        entries.pop()
    start(entries, str(Path(__file__).parent))
'''
BROWSER_START = """        if os.environ.get({child!r}, "") != "1":
            try:
                from .browser_terminal.compiled import run

                exit_code = run(program_file(), NAME, {child!r}, {ui_env!r})
            except Exception:
                import traceback

                from .text_dialog import show

                show(NAME, traceback.format_exc(), ("Close",))
                exit_code = 1
            raise SystemExit(exit_code)
""".rstrip()
NUITKA_PLUGIN = f"""from nuitka.plugins.PluginBase import NuitkaPluginBase


class PyAppBuild(NuitkaPluginBase):
    plugin_name = "pyapp-build"
    plugin_desc = "Starts the launcher's parts before the main script."

    @staticmethod
    def createPreModuleLoadCode(module):
        if module.getFullName() == "__main__":
            return {NUITKA_START_CODE!r}, "Logs, splash screen and taskbar menu."
"""
# PyInstaller runs hook files itself. Its splash screen is a fixed picture, so this one adds the
# moving loading bar to the script that shows it; without it the picture still shows.
PYINSTALLER_HOOK = """try:
    from PyInstaller.building.splash import Splash

    if not hasattr(Splash, "pyapp_original"):
        Splash.pyapp_original = Splash.generate_script
        Splash.generate_script = lambda self: self.pyapp_original() + {script!r}
except Exception:
    pass
"""


class Parts(NamedTuple):
    """What one build gets."""

    name: str  # the app's name, also the .exe's
    version: str = ""
    entries: Sequence[Entry] = ()  # the taskbar menu
    logs: bool = False
    console: bool = False
    splash: bool = False
    report_url: str = ""  # where the crash message reports a problem
    update_repository: str = ""  # "owner/name" to look for newer releases
    copyright: str = ""  # for the file's details in Explorer
    build: str = ""  # how it was built, for logs and problem reports
    help_url: str = ""  # what pyapp_api.open_help opens
    github_page: str = ""  # what pyapp_api.open_github_page opens
    built_with: Sequence[str] = ()  # "name==version" of the app's packages
    user_state_id: str = ""
    user_state_mode: str = "prompt_installed"
    user_data_folder: str = ""
    user_settings_file: Optional[Path] = None
    user_settings_defaults: Optional[Path] = None
    focus: bool = False
    browser: bool = False
    instance_policy: str = "allow"
    stop_timeout: float = 5.0
    main_args: Sequence[str] = ()
    main_environment: Optional[Dict[str, str]] = None
    window_settings: Optional[Dict[str, object]] = None
    interrupt_action: str = "interrupt"
    recovery_script: Optional[Path] = None


def file_name(program_name: str) -> str:
    """The .exe's name without its ending, and that of its folder in Documents."""
    return sanitize_filename(program_name, max_length=100)


def parts_for(
    s: Union[ModuleType, SimpleNamespace],
    variant: str,
    jump_list: bool = True,
    logs: bool = True,
    compiler: str = "",
) -> Parts:
    """What a build with these options gets, from the developer settings.

    GitHub addresses need an explicit github_repository, like in the taskbar menu (build_jump_list).
    """
    from pyapp.DONT_CHANGE.scripts.config import help_target
    from pyapp.DONT_CHANGE.scripts.github.issues import github_page, new_issue_url, update_repository

    console = variant != "no_terminal"
    version = (getattr(s, "app_version", None) or "").strip()
    named = bool((s.github_repository or "").strip())
    help_address = help_target(s)
    updates = named and version and getattr(s, "check_for_app_updates", False)
    configured = getattr(s, "user_settings_path", "")
    portable = Path(settings_file(configured, None)) if configured else None
    return Parts(
        name=s.program_name,
        version=version,
        entries=menu_entries(s, True, logs and not console, logs) if jump_list else (),
        logs=logs,
        console=console,
        splash=splash_wanted(s, variant),
        report_url=new_issue_url(s, "bug") if named and logs else "",
        # A console program may run in scripts: no message that waits for a click.
        update_repository=update_repository(s) if updates and not console else "",
        copyright=_copyright(),
        user_state_id=getattr(s, "user_state_id", ""),
        user_state_mode=getattr(s, "user_state_mode", "prompt_installed"),
        user_data_folder=getattr(s, "user_data_folder", ""),
        user_settings_file=portable,
        user_settings_defaults=settings_defaults(portable) if portable is not None else None,
        instance_policy=getattr(s, "instance_policy", "allow"),
        stop_timeout=getattr(s, "stop_timeout_seconds", 5.0),
        main_args=getattr(s, "main_args", ()),
        main_environment=getattr(s, "main_environment", {}),
        window_settings={
            "set_app_window_title": getattr(s, "set_app_window_title", True),
            "set_app_window_icon": getattr(s, "set_app_window_icon", True),
            "app_window_title_bar": getattr(s, "app_window_title_bar", ""),
            "app_window_always_on_top": getattr(s, "app_window_always_on_top", False),
            "remember_app_window_placement": getattr(s, "remember_app_window_placement", False),
            "start_maximized": getattr(s, "start_maximized", False),
            "start_minimized": getattr(s, "start_minimized", False),
            "have_running_animation_in_taskbar": getattr(s, "have_running_animation_in_taskbar", False),
            "close_to_tray": getattr(s, "close_app_window_to_tray", False),
            "tray_notification": getattr(s, "notify_when_hidden_in_tray", True),
        },
        interrupt_action=getattr(s, "keyboard_interrupt_action", "interrupt"),
        recovery_script=Path(paths.DEV_SETTINGS_PATH).parent / s.after_interpreter_crash_script
        if getattr(s, "after_interpreter_crash_script", "")
        else None,
        browser=variant == "browser",
        # Only a web address: the project's files are not part of the build.
        help_url=help_address if re.match(r"https?://", help_address) else "",
        github_page=github_page(s) if named else "",
        build=", ".join(
            part
            for part in (
                compiler,
                "single file",
                "browser terminal" if variant == "browser" else "with console" if console else "no console",
            )
            if part
        ),
    )


def add_to_build(
    parts: Parts, folder: Path, python: str, backend: str, env: Dict[str, str], extra_args: Sequence[str]
) -> List[str]:
    """Write the package into ``folder``, put it on the compiler's import path; returns the compiler options.

    Parameters
    ----------
    parts
        What the build gets.
    folder
        An existing folder that stays until the compiler finished.
    python
        The app's Python: the license texts are those of its packages.
    backend
        "nuitka" or "pyinstaller".
    env
        The compiler's environment; changed here.
    extra_args
        The other compiler options: a splash screen of the app's own replaces this one.
    """
    package = folder / PACKAGE
    package.mkdir()
    modules = ["app_logs.py", "leak_patterns.py", "app_splash.py", "app_icon.py", "app_packages.py"]
    modules += ["app_uninstall.py", "text_dialog.py", "user_state.py", "file_tools.py", "settings_module.py"]
    modules += ["app_jump_list.py", "jump_list.py", "com_tools.py", "clipboard.py"]
    if parts.update_repository:
        modules.append("app_update_hint.py")  # only then: it needs the network modules
    for name in modules:
        shutil.copyfile(Path(paths.SCRIPTS_DIR) / "standalone" / name, package / name)
    if parts.browser:
        shutil.copytree(
            Path(paths.SCRIPTS_DIR).parent / "browser_terminal",
            package / "browser_terminal",
            ignore=shutil.ignore_patterns("web", "tests", "__pycache__", "README.md", "LICENSE.txt"),
        )
    settings_target = parts.user_settings_file
    defaults = parts.user_settings_defaults or settings_target
    code = PACKAGE_CODE.format(
        settings_name=settings_target.name if settings_target is not None else "",
        settings_contents=defaults.read_bytes() if defaults is not None and defaults.is_file() else None,
        name=parts.name,
        folder=file_name(parts.name),
        logs=parts.logs,
        instance_policy="focus" if parts.focus else parts.instance_policy,
        stop_timeout=parts.stop_timeout,
        main_args=list(parts.main_args),
        main_environment=parts.main_environment or {},
        window_settings=parts.window_settings or {},
        launch_mode="browser" if parts.browser else "conhost" if parts.console else "no_terminal",
        interrupt_action=parts.interrupt_action,
        has_recovery=parts.recovery_script is not None,
        browser_child=BROWSER_CHILD,
        version=parts.version,
        console=parts.console,
        browser_start=BROWSER_START.format(child=BROWSER_CHILD, ui_env=paths.BROWSER_UI_ENV_VAR)
        if parts.browser
        else "",
        report_url=parts.report_url,
        update_repository=parts.update_repository,
        licenses=LICENSES,
        licenses_target=LICENSES_TARGET,
        settings_target=SETTINGS_TARGET,
        entries=list(parts.entries),
        marker=DATA_FOLDER,
        system=SYSTEM,
        build=parts.build,
        built_with=list(parts.built_with),
        info={
            "version": parts.version,
            "build": parts.build,
            "help": parts.help_url,
            "github": parts.github_page,
            "user_state_id": parts.user_state_id,
            "user_state_mode": parts.user_state_mode,
            "user_data_folder": parts.user_data_folder,
            "name": parts.name,
        },
    )
    (package / "__init__.py").write_text(code, encoding="utf-8")
    env["PYTHONPATH"] = str(folder) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    data: List[Path] = []
    if parts.window_settings and Path(paths.ICON_PATH).is_file():
        icon = folder / "app.ico"
        shutil.copyfile(paths.ICON_PATH, icon)
        data.append(icon)
    if parts.recovery_script is not None:
        # Nuitka skips .py files in data mappings. runpy can execute this source resource.
        recovery = folder / "crash_recovery.txt"
        shutil.copyfile(parts.recovery_script, recovery)
        data.append(recovery)
    if _write_licenses(folder / LICENSES, python):
        # The file that people open from the taskbar menu also tells them what they have.
        texts = (folder / LICENSES).read_text(encoding="utf-8")
        title = f"{parts.name} {parts.version}".strip() + (f" ({parts.build})" if parts.build else "")
        (folder / LICENSES).write_text(f"{title}\n\n{texts}", encoding="utf-8")
        data.append(folder / LICENSES)
    own_splash = any(argument.startswith(SPLASH_OPTIONS[backend]) for argument in extra_args)
    options = _splash_options(parts, folder, backend) if parts.splash and not own_splash else []
    options += _details_options(parts, folder, backend, extra_args)
    if parts.browser:
        terminal = Path(paths.SCRIPTS_DIR).parent / "browser_terminal"
        destination = f"{PACKAGE}/browser_terminal"
        if backend == "pyinstaller":
            options += [
                f"--add-data={terminal / 'web'}{os.pathsep}{destination}/web",
                f"--add-data={terminal / 'LICENSE.txt'}{os.pathsep}{destination}",
            ]
        else:
            options += [
                f"--include-data-dir={terminal / 'web'}={destination}/web",
                f"--include-data-files={terminal / 'LICENSE.txt'}={destination}/LICENSE.txt",
            ]
    if backend == "pyinstaller":
        if parts.splash or own_splash:
            options.append("--hidden-import=pyi_splash")  # closes it, see app_splash.py
        hook = folder / "start_pyapp_build.py"
        hook.write_text(START_CODE, encoding="utf-8")
        return [
            f"--runtime-hook={hook}",
            f"--hidden-import={PACKAGE}",
            *(f"--add-data={path}{os.pathsep}{PACKAGE}" for path in data),
            *options,
        ]
    plugin = folder / "nuitka_plugin.py"
    plugin.write_text(NUITKA_PLUGIN, encoding="utf-8")
    return [
        f"--user-plugin={plugin}",
        f"--include-package={PACKAGE}",
        *(f"--include-data-files={path}={PACKAGE}/{path.name}" for path in data),
        *options,
    ]


def splash_wanted(s: Union[ModuleType, SimpleNamespace], variant: str) -> bool:
    """A single .exe without a console shows the splash while it unpacks, if normal starts show it too."""
    shown = getattr(s, "show_splash_screen_for_no_terminal_start", False)
    return variant == "no_terminal" and bool(shown)


# --- Private helpers ---


def _copyright() -> str:
    """The first copyright line of the app's license file; "" without one."""
    for path in sorted(Path(paths.SHORTCUT_OUTPUT_DIR).glob("LICEN[CS]E*")):
        with contextlib.suppress(OSError):
            match = re.search(r"(?mi)^\W*(Copyright\b.*\d{4}.*)$", path.read_text(encoding="utf-8", errors="replace"))
            if match:
                return match.group(1).strip()
    return ""


def _details_options(parts: Parts, folder: Path, backend: str, extra_args: Sequence[str]) -> List[str]:
    """Name, version and copyright for Explorer's Properties > Details; own options in extra_args win."""
    numbers = re.match(r"\d+(?:\.\d+){0,3}", parts.version.lstrip("v"))
    four = ([int(part) for part in numbers.group().split(".")] + [0, 0, 0])[:4] if numbers else [0, 0, 0, 0]
    if backend == "nuitka":
        own = ("--product-", "--file-version", "--file-description", "--copyright", "--company-name")
        # Nuitka needs a version for any of them.
        if not numbers or max(four) > 65535 or any(argument.startswith(own) for argument in extra_args):
            return []
        version = ".".join(str(part) for part in four)
        return [
            f"--product-name={parts.name}",
            f"--file-description={parts.name}",
            f"--product-version={version}",
            f"--file-version={version}",
            *([f"--copyright={parts.copyright}"] if parts.copyright else []),
        ]
    if max(four) > 65535 or any(argument.startswith("--version-file") for argument in extra_args):
        return []
    texts = {
        "FileDescription": parts.name,
        "ProductName": parts.name,
        "OriginalFilename": file_name(parts.name) + ".exe",
        "FileVersion": parts.version,
        "ProductVersion": parts.version,
        "LegalCopyright": parts.copyright,
    }
    values = ", ".join(f"StringStruct({key!r}, {value!r})" for key, value in texts.items() if value)
    details = folder / "version_details.txt"
    details.write_text(
        f"VSVersionInfo(ffi=FixedFileInfo(filevers={tuple(four)}, prodvers={tuple(four)}), kids=["
        f"StringFileInfo([StringTable('040904B0', [{values}])]), "
        "VarFileInfo([VarStruct('Translation', [1033, 1200])])])\n",
        encoding="utf-8",
    )
    return [f"--version-file={details}"]


def _splash_options(parts: Parts, folder: Path, backend: str) -> List[str]:
    """Draw the splash screen of a normal start as a picture; [] when this PC cannot (e.g. without Tk)."""
    from pyapp.DONT_CHANGE.scripts.config import settings
    from pyapp.DONT_CHANGE.scripts.desktop.splash import picture_command

    picture = folder / "splash.png"
    # PyInstaller's window has no half-transparent pixels, so no glow around the card.
    command = picture_command(settings(), str(picture), flat=backend == "pyinstaller")
    # Fixed helper, separate literal arguments.
    drawn = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)  # noqa: S603
    if drawn.returncode or not picture.is_file():
        reason = ((drawn.stderr or "").strip().splitlines() or ["unknown error"])[-1]
        print_warn(f"The splash screen could not be drawn, so {parts.name} starts without one ({reason}).")
        return []
    options = [f"{SPLASH_OPTIONS[backend]}={picture}"]
    if backend == "pyinstaller":
        hooks = folder / "hooks"
        hooks.mkdir()
        (hooks / f"hook-{PACKAGE}.py").write_text(PYINSTALLER_HOOK.format(script=drawn.stdout), encoding="utf-8")
        options.append(f"--additional-hooks-dir={hooks}")
    return options


def _write_licenses(target: Path, python: str) -> bool:
    """Collect the license texts of Python and of every package in the app's environment."""
    worker = Path(__file__).with_name("license_texts.py")
    command = [python, "-X", "utf8", str(worker), str(target), str(Path(paths.DATA_DIR) / "licenses")]
    # The app's Python runs the launcher's own script.
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", check=False)  # noqa: S603
    if result.returncode:
        reason = ((result.stderr or "").strip().splitlines() or ["unknown error"])[-1]
        print_warn(f"The license texts of the packages could not be collected ({reason}).")
        return False
    print_info(result.stdout.strip())
    return True
