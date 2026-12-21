"""Dispatch developer commands and present the interactive menus.

The Windows developer tools launcher routes through B/run.bat and entrypoint.py.
Command handlers live alongside this module.
"""

from __future__ import annotations

import os
import sys
from functools import partial
from pathlib import Path
from typing import Callable, List, NamedTuple, Optional, Sequence, Tuple

from pyapp.DONT_CHANGE.scripts.banner import print_banner
from pyapp.DONT_CHANGE.scripts.console_tools import (
    ANSI_BOLD,
    ANSI_DIM,
    ANSI_GOOD,
    ANSI_HEADING,
    ask,
    enable_ansi,
    menu_operation,
    print_choices,
    print_error,
    print_heading,
    print_info,
    result_folder,
    styled,
    tool_cancelled,
    tool_progress,
    wait_for_enter,
)
from pyapp.DONT_CHANGE.scripts.dev_tools.app_checks import cmd_check_pyrefly, cmd_check_ruff, cmd_check_ruff_pyrefly
from pyapp.DONT_CHANGE.scripts.dev_tools.app_tests import cmd_run_tests, cmd_test_preview
from pyapp.DONT_CHANGE.scripts.dev_tools.common import clear_tool_result, run_menu_action, show_tool_result
from pyapp.DONT_CHANGE.scripts.dev_tools.compilation import (
    LINUX_CONFIG,
    cmd_clean_compilation,
    cmd_compilation_edit,
    cmd_compilation_help,
    cmd_compilation_presets,
    cmd_compilation_rebuild,
    cmd_compile_app,
    cmd_validate_syntax,
    configured_preset,
    preset_menu_groups,
)
from pyapp.DONT_CHANGE.scripts.dev_tools.housekeeping import (
    cmd_clean,
    cmd_remove_shortcuts,
    cmd_settings_diff,
    cmd_status,
    cmd_test,
)
from pyapp.DONT_CHANGE.scripts.dev_tools.linux_build import (
    cmd_compile_linux,
    cmd_run_linux_build,
    cmd_setup_linux,
    cmd_test_linux,
    linux_menu_groups,
)
from pyapp.DONT_CHANGE.scripts.dev_tools.migration import cmd_check_migration
from pyapp.DONT_CHANGE.scripts.dev_tools.package_files import cmd_package_files
from pyapp.DONT_CHANGE.scripts.dev_tools.package_list import cmd_list_packages
from pyapp.DONT_CHANGE.scripts.dev_tools.packages import (
    cmd_add,
    cmd_clear_packages,
    cmd_export,
    cmd_find_imports,
    cmd_install_requirements,
    cmd_remove,
    cmd_reset_imports,
    cmd_sync,
    cmd_terminal,
    cmd_upgrade,
)
from pyapp.DONT_CHANGE.scripts.dev_tools.python_versions import cmd_change_python, cmd_update_python
from pyapp.DONT_CHANGE.scripts.dev_tools.release_app import cmd_release_app
from pyapp.DONT_CHANGE.scripts.dev_tools.self_contained import cmd_make_self_contained, cmd_undo_self_contained
from pyapp.DONT_CHANGE.scripts.dev_tools.update_launcher import cmd_update_launcher
from pyapp.DONT_CHANGE.scripts.errors import LaunchCancelled

# The shared entrypoint reads these from the executed module.
fail_message = "Dev tool failed: {e}"
pause_on_success = True

# Menus and terminals handle their own interaction before returning.
NO_PAUSE = {"menu", "terminal", "compilation", "compilation-linux"}


class _SettingsMenuEntry(NamedTuple):
    """A file opened by choosing 0 in a menu."""

    label: str
    description: str
    path: Path


class _MenuEntry(NamedTuple):
    """One numbered line of a menu and the command it runs."""

    command: str
    line: str
    arguments: Sequence[str] = ()
    default_name: str = ""  # set for the entry that Enter runs: its name in the question


_MenuGroup = Tuple[str, List[_MenuEntry]]  # title, entries


def cmd_startup_profile(arguments: List[str]) -> None:
    """Launch the app once in terminal mode and measure startup."""
    from pyapp.DONT_CHANGE.scripts.startup_profile import cmd_startup_profile as profile

    profile(arguments)


def cmd_compilation_menu(_arguments: List[str]) -> None:
    """Build for Windows or Linux, make a portable copy, and edit build settings."""

    def groups() -> List[_MenuGroup]:
        default = configured_preset()
        return [
            (
                "Portable and release builds",
                [
                    _MenuEntry(
                        "compile-app",
                        "Build release locally".ljust(24)
                        + styled("Use the Windows presets GitHub Actions builds for a tagged release.", ANSI_DIM),
                        ("--on-existing", "prompt", "--github"),
                    ),
                ],
            ),
            *(
                (
                    title,
                    [
                        _MenuEntry(
                            "compile-app",
                            _preset_line(label, description, is_default=preset == default),
                            ["--on-existing", "prompt", "--preset", preset],
                            f"{title} / {label}" if preset == default else "",
                        )
                        for preset, label, description in presets
                    ],
                )
                for title, presets in preset_menu_groups()
            ),
            *_command_groups(COMPILATION_GROUPS),
        ]

    portable = _MenuEntry(
        "make-self-contained",
        "Make portable".ljust(24) + styled("Bundle Python and packages so the app can run offline.", ANSI_DIM),
    )
    _run_menu(groups, zero_entry=portable)


def cmd_linux_compilation_menu(_arguments: List[str]) -> None:
    """Build a folder or executable in WSL, test a finished build, or set up WSL."""

    def groups() -> List[_MenuGroup]:
        default = configured_preset(LINUX_CONFIG)
        builds = [
            (
                title,
                [
                    _MenuEntry(
                        "compile-linux",
                        _preset_line(label, description, is_default=preset == default),
                        ("--on-existing", "prompt", "--preset", preset),
                        f"{title.partition(' · ')[0]} / {label}" if preset == default else "",
                    )
                    for preset, label, description in presets
                ],
            )
            for title, presets in linux_menu_groups()
        ]
        return [*builds, *_command_groups(LINUX_COMPILATION_GROUPS)]

    _run_menu(groups, back=True)


def cmd_report_problem(_arguments: List[str]) -> None:
    """Open the app's problem report form."""
    from pyapp.DONT_CHANGE.scripts.actions.report_issue import open_report

    open_report("app", "bug")


def cmd_request_feature(_arguments: List[str]) -> None:
    """Open the app's feature request form."""
    from pyapp.DONT_CHANGE.scripts.actions.report_issue import open_report

    open_report("app", "feature")


def cmd_check_for_updates(_arguments: List[str]) -> None:
    """Check GitHub for a newer release of the app."""
    from pyapp.DONT_CHANGE.scripts.actions.check_for_updates import update_message
    from pyapp.DONT_CHANGE.scripts.config import settings

    title, message, url = update_message(settings())
    print_heading(title)
    print_info(message)
    if url:
        print_info(url)


COMMANDS = {
    "compilation": cmd_compilation_menu,
    "compilation-linux": cmd_linux_compilation_menu,
    "compilation-presets": cmd_compilation_presets,
    "compilation-rebuild": cmd_compilation_rebuild,
    "compilation-edit": cmd_compilation_edit,
    "compilation-help": cmd_compilation_help,
    "compile-app": cmd_compile_app,
    "compile-linux": cmd_compile_linux,
    "setup-linux": cmd_setup_linux,
    "test-linux": cmd_test_linux,
    "run-linux-build": cmd_run_linux_build,
    "validate-syntax": cmd_validate_syntax,
    "clean-compilation": cmd_clean_compilation,
    "list-packages": cmd_list_packages,
    "add": cmd_add,
    "remove": cmd_remove,
    "clear-packages": cmd_clear_packages,
    "upgrade": cmd_upgrade,
    "sync": cmd_sync,
    "find-imports": cmd_find_imports,
    "reset-imports": cmd_reset_imports,
    "install-requirements": cmd_install_requirements,
    "package-files": cmd_package_files,
    "terminal": cmd_terminal,
    "change-python": cmd_change_python,
    "update-python": cmd_update_python,
    "make-self-contained": cmd_make_self_contained,
    "undo-self-contained": cmd_undo_self_contained,
    "export": cmd_export,
    "clean": cmd_clean,
    "remove-shortcuts": cmd_remove_shortcuts,
    "status": cmd_status,
    "startup-profile": cmd_startup_profile,
    "settings-diff": cmd_settings_diff,
    "check-ruff": cmd_check_ruff,
    "check-pyrefly": cmd_check_pyrefly,
    "check-ruff-pyrefly": cmd_check_ruff_pyrefly,
    "run-tests": cmd_run_tests,
    "test-preview": cmd_test_preview,
    "check-migration": cmd_check_migration,
    "test": cmd_test,
    "update-launcher": cmd_update_launcher,
    "report-problem": cmd_report_problem,
    "request-feature": cmd_request_feature,
    "check-for-updates": cmd_check_for_updates,
    "release-app": cmd_release_app,
}


# The compilation menu, below the presets.
COMPILATION_GROUPS = (
    ("Linux", ("compilation-linux",)),
    ("Build settings and help", ("compilation-edit", "compilation-rebuild", "compilation-help", "clean-compilation")),
)
LINUX_COMPILATION_GROUPS = (("Test and setup", ("run-linux-build", "setup-linux")),)
# Every command except COMMAND_LINE_ONLY and those of the compilation menu, in the order and groups of the menu.
MENU_GROUPS = (
    (
        "Packages",
        (
            "list-packages",
            "add",
            "remove",
            "clear-packages",
            "upgrade",
            "sync",
            "find-imports",
            "reset-imports",
            "install-requirements",
            "package-files",
            "terminal",
            "export",
        ),
    ),
    ("Python", ("change-python", "update-python")),
    ("App checks", ("check-ruff", "check-pyrefly", "check-ruff-pyrefly")),
    (
        "Project",
        (
            "run-tests",
            "test-preview",
            "check-migration",
            "status",
            "startup-profile",
            "settings-diff",
            "clean",
            "remove-shortcuts",
            "make-self-contained",
            "undo-self-contained",
            "update-launcher",
        ),
    ),
    ("Build", ("compilation",)),
    ("GitHub", ("report-problem", "request-feature", "check-for-updates", "release-app")),
)
COMMAND_LINE_ONLY = (
    "test",  # template development: run by DONT_CHANGE/pyapp_tools/tests/run_all.bat
    "compile-app",  # the compilation menu has an entry for each preset instead
    "compile-linux",  # the Linux menu has an entry for each output format
    "compilation-presets",  # the compilation menu lists them
    "test-linux",  # existing projects may call it; the Linux menu tests finished builds instead
    "validate-syntax",  # every build does it first
)
# Menus, and commands that wait for Enter themselves: no pause after them.
NO_RETURN_PAUSE = ("compilation", "compilation-linux", "compilation-edit", "compilation-rebuild")
# Arguments a command gets when it is chosen in the menu (on the command line it gets none).
MENU_ARGUMENTS = {
    "run-tests": ["--choose"],
    "check-ruff": ["--choose"],
    "check-pyrefly": ["--choose"],
    "check-ruff-pyrefly": ["--choose"],
}
MENU_LABELS = {
    "compilation-linux": "Linux build tools",
    "setup-linux": "Set up Linux builds",
    "run-linux-build": "Test a Linux build",
    "compilation-edit": "Edit build settings",
    "compilation-rebuild": "When a build exists",
    "compilation-help": "Compare build options",
    "clean-compilation": "Delete build output",
}
# For the commands that do not start with a heading of their own.
HEADINGS = {
    "add": "Add packages",
    "remove": "Remove packages",
    "upgrade": "Upgrade packages",
    "sync": "Sync packages",
    "export": "Export requirements",
    "update-python": "Update Python",
    "remove-shortcuts": "Remove shortcuts",
}


# Only operations that can leave the user waiting. Menus and quick queries stay quiet.
PROGRESS_LABELS = {
    **{name: HEADINGS[name] for name in ("add", "remove", "upgrade", "sync", "update-python")},
    "clear-packages": "Clear packages",
    "find-imports": "Find imports",
    "reset-imports": "Reset packages",
    "install-requirements": "Install requirements",
    "package-files": "Package files",
    "change-python": "Change Python",
    "make-self-contained": "Make self-contained",
    "undo-self-contained": "Undo self-contained",
    "update-launcher": "Update launcher",
    "release-app": "Prepare release",
    "startup-profile": "Startup profile",
    "check-ruff": "Ruff",
    "check-pyrefly": "Pyrefly",
    "check-ruff-pyrefly": "App checks",
    "run-tests": "App tests",
    "test-preview": "Test preview",
    "test": "Launcher tests",
    "compile-app": "Windows build",
    "compile-linux": "Linux build",
    "clean-compilation": "Delete build output",
    "setup-linux": "Linux setup",
    "test-linux": "Linux tests",
    "run-linux-build": "Linux build test",
}


def run_command(name: str, arguments: List[str]) -> None:
    if name in HEADINGS:
        print_heading(HEADINGS[name])
    label = PROGRESS_LABELS.get(name, "")
    if "--dry-run" in arguments or "--help" in arguments or "-h" in arguments:
        label = ""
    with tool_progress(label):
        return COMMANDS[name](arguments)


def cmd_menu(_arguments: List[str]) -> None:
    """Interactive menu of all commands."""
    from pyapp.DONT_CHANGE import pyapp_settings as paths

    _command_menu(
        MENU_GROUPS,
        settings_entry=_SettingsMenuEntry(
            "developer_settings.py",
            "Open the app's settings: name, Python, packages, logs, windows, shortcuts",
            Path(paths.DEV_SETTINGS_PATH),
        ),
    )


def main() -> None:
    """Run the requested developer command or show the main menu."""
    global pause_on_success
    enable_ansi()
    print_banner(animate=True, blank_after=False)
    if sys.argv[1:2] == ["dev"]:  # DONT_CHANGE\\B\\run.bat passes its own first word on
        del sys.argv[1]
    command = sys.argv[1] if len(sys.argv) > 1 else "menu"
    if command == "menu" and len(sys.argv) > 2:
        # "Open Developer Tools Menu.cmd add requests": run that command instead of showing the menu.
        del sys.argv[1]
        command = sys.argv[1]
    _set_window_title_and_icon(command)
    if command in NO_PAUSE:
        pause_on_success = False
    if command == "menu":
        _tell_about_launcher_update()
        return cmd_menu(sys.argv[2:])
    if command not in COMMANDS:
        raise SystemExit("Unknown command. Use one of: menu, " + ", ".join(COMMANDS))
    try:
        run_command(command, sys.argv[2:])
        if tool_cancelled():
            pause_on_success = False
        folder = result_folder()
        if (
            folder is not None
            and sys.stdin is not None
            and sys.stdin.isatty()
            and os.environ.get("PYAPP_ENTRYPOINT_NO_PAUSE") != "1"
        ):
            _offer_output_folder(folder, "close")
            pause_on_success = False
    except (LaunchCancelled, EOFError):
        raise
    except (Exception, SystemExit) as error:
        if command not in PROGRESS_LABELS and (not isinstance(error, SystemExit) or error.code):
            show_tool_result(command, "FAILED")
        raise


# --- Private helpers ---


def _command_menu(
    definitions: Sequence[Tuple[str, Sequence[str]]], settings_entry: Optional[_SettingsMenuEntry] = None
) -> None:
    """A menu of commands with their descriptions."""
    _run_menu(lambda: _command_groups(definitions), settings_entry)


def _command_groups(definitions: Sequence[Tuple[str, Sequence[str]]]) -> List[_MenuGroup]:
    return [
        (
            title,
            [
                _MenuEntry(
                    name,
                    MENU_LABELS.get(name, name).ljust(24)
                    + styled((COMMANDS[name].__doc__ or "").strip().splitlines()[0], ANSI_DIM),
                    MENU_ARGUMENTS.get(name, ()),
                )
                for name in group
            ],
        )
        for title, group in definitions
    ]


def _preset_line(label: str, description: str, *, is_default: bool) -> str:
    """A build in the menu; the one that Enter runs is green and marked."""
    if not is_default:
        return label.ljust(24) + styled(description, ANSI_DIM)
    highlight = ANSI_GOOD + ANSI_BOLD
    return styled(label.ljust(24), highlight) + styled(description, ANSI_DIM) + styled("  <- Enter", highlight)


def _open_settings_entry(entry: _SettingsMenuEntry) -> None:
    """Open entry 0 in VS Code (else Notepad)."""
    from pyapp.DONT_CHANGE.scripts.console_tools import open_in_editor, print_info

    open_in_editor(str(entry.path))
    print_info(f"Opened {entry.path}")


def _run_menu(
    load_groups: Callable[[], List[_MenuGroup]],
    settings_entry: Optional[_SettingsMenuEntry] = None,
    *,
    zero_entry: Optional[_MenuEntry] = None,
    back: bool = False,
) -> None:
    """Numbered menu of the groups, loaded anew each time; runs the chosen command until Enter.

    With a default entry, Enter runs that one.
    Entry 0 can open a settings file or run a command.
    """
    while True:
        groups = load_groups()
        entries = [entry for _, group in groups for entry in group]
        default = next((entry for entry in entries if entry.default_name), None)
        if settings_entry is not None:
            print_heading("Settings")
            label = settings_entry.label.ljust(22)
            description = styled(settings_entry.description, ANSI_DIM)
            print(f"  {styled(' 0', ANSI_HEADING)}  {label}{description}")
        if zero_entry is not None:
            title, first = groups[0]
            groups[0] = (title, [zero_entry, *first])
        number = 1
        for title, group in groups:
            if zero_entry is not None and group[0] == zero_entry:
                number = 0
            prefix, separator, kind = title.partition(" · ")
            print_heading(prefix + separator, suffix=kind.upper())
            print_choices((entry.line for entry in group), start=number)
            number += len(group)
        print()
        try:
            enter = default.default_name if default else "back" if back else "quit"
            leave = ", q = back" if default and back else ""
            answer = ask(f"Choose a number (Enter = {enter}{leave}):").strip()
        except (EOFError, KeyboardInterrupt):
            return
        selected = None if answer else default
        if answer.lower() == "q" or not (answer or selected):
            return
        if settings_entry is not None and answer == "0":
            try:
                _open_settings_entry(settings_entry)
            except OSError as error:
                print_error(f"Could not open {settings_entry.path}: {error}")
            continue
        lowest = 0 if settings_entry is not None or zero_entry is not None else 1
        if answer == "0":
            selected = zero_entry
        elif answer.isdecimal() and 1 <= int(answer) <= len(entries):
            selected = entries[int(answer) - 1]
        if selected is None:
            print_error(f"Please enter a number from {lowest} to {len(entries)}.")
            continue
        with menu_operation():
            succeeded = run_menu_action(partial(run_command, selected.command, list(selected.arguments)))
        if not succeeded or tool_cancelled() or selected.command in NO_RETURN_PAUSE:
            clear_tool_result()
            continue
        # The menu would otherwise push the result out of sight.
        print()
        folder = result_folder()
        if folder is None:
            wait_for_enter("Press Enter to return to the menu.")
        else:
            _offer_output_folder(folder, "back")
        clear_tool_result()


def _offer_output_folder(folder: Path, enter: str) -> None:
    try:
        if ask(f"Open the output folder? (y = open, Enter = {enter}):").strip().lower() in ("y", "yes"):
            from pyapp.DONT_CHANGE.scripts.app_api_support import show_in_explorer

            parent, selected = (folder.parent, str(folder)) if folder.is_file() else (folder, "")
            if not show_in_explorer(str(parent), selected, new_window=True):
                print_error(f"Could not open {folder}.")
    except (EOFError, KeyboardInterrupt):
        pass


def _set_window_title_and_icon(command: str) -> None:
    """Give the window the app's icon and its launching filename as the title when available."""
    from pyapp.DONT_CHANGE import pyapp_settings as paths
    from pyapp.DONT_CHANGE.scripts.console_tools import set_terminal_icon, set_terminal_title

    title = os.environ.get("PYAPP_TERMINAL_TITLE")
    if not title:
        try:
            from pyapp.DONT_CHANGE.scripts.config import settings

            name = settings().program_name
        except Exception:
            name = "PyApp"  # a broken settings file is reported by the tool itself, right after this
        purpose = {"menu": "Developer Tools", "compilation": "Compilation Tools"}.get(command, command)
        title = f"{name} - {purpose}"
    set_terminal_title(title)
    set_terminal_icon(paths.ICON_PATH)


def _tell_about_launcher_update() -> None:
    """check_for_launcher_updates: mention a newer launcher release when the menu opens (once a day online)."""
    try:
        from pyapp.DONT_CHANGE.scripts.config import settings
        from pyapp.DONT_CHANGE.scripts.github.update_check import tell_about_update

        tell_about_update(settings().check_for_launcher_updates)
    except Exception:
        # A broken settings file is reported by the menu's own tools right after this.
        from pyapp.DONT_CHANGE.scripts.diagnostics import note_ignored

        note_ignored("launcher update check before the menu")
