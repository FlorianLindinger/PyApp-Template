"""Run the optional Ruff and Pyrefly checks against the submitted app checkout."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import List, Optional, Tuple

from _paths import CODE_DIR, PROJECT_ROOT
from verify_launcher import run_pyrefly, tool_command

sys.path.insert(0, str(CODE_DIR))
from pyapp.DONT_CHANGE.scripts.config import APP_CHECK_EXCLUDES_HELP, app_check_excludes, settings
from pyapp.DONT_CHANGE.scripts.errors import SettingsError

EXCLUDED = ("code/pyapp/DONT_CHANGE", "code/pyapp/generated", "code/pyapp/compiled", "code/pyapp/compilation/output")


def main(
    interpreter: str,
    ruff_enabled: bool,
    pyrefly_preset: str,
    *,
    action: Optional[str] = "Commit",
    ruff_select: str = "",
    allow_warnings: bool = False,
) -> int:
    """Check app sources with the enabled tools and use the app Python for imports."""
    hint = 'Click "Show Command Output" for details.'
    commands: List[Tuple[str, List[str]]] = []
    try:
        folders = app_check_excludes(getattr(settings(), "app_check_exclude_folders", []))
        if folders is None:
            raise SettingsError(f"app_check_exclude_folders: {APP_CHECK_EXCLUDES_HELP}")
        if ruff_enabled:
            ruff = tool_command("ruff")
            # The template's forwarding module intentionally uses a wildcard import.
            scope = ["code", "--extend-exclude", ",".join((*EXCLUDED, *folders, "code/pyapp_api.py"))]
            lint = [*ruff, "check", "--no-fix", *scope]
            if ruff_select:
                lint.extend(("--select", ruff_select))
            commands.extend(
                (
                    ("Ruff lint", lint),
                    ("Ruff format", [*ruff, "format", "--check", *scope]),
                )
            )
        if pyrefly_preset != "off":
            commands.append(("Pyrefly", _pyrefly_command(interpreter, pyrefly_preset, folders)))
    except (FileNotFoundError, SettingsError) as error:
        print(f"{action} blocked: {error} {hint}" if action else str(error), file=sys.stderr)
        return 1

    problems: List[str] = []
    output: List[str] = []
    for label, command in commands:
        # The tool and its arguments come from the tool resolver and the staged project.
        if label == "Pyrefly":
            result = run_pyrefly(command, PROJECT_ROOT, capture=True, allow_warnings=allow_warnings)
        else:
            result = subprocess.run(  # noqa: S603
                command, cwd=PROJECT_ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False
            )
        if result.returncode:
            problems.append(label)
        if result.returncode or (label == "Pyrefly" and action is None):
            output.append(result.stdout.decode("utf-8", "replace").strip())
    if not problems:
        for diagnostics in output:
            if diagnostics:
                print(diagnostics)
        return 0
    failed = ", ".join(problems)
    headline = (
        f"{action} blocked on main: app checks failed ({failed}). {hint}"
        if action
        else (f"App checks failed ({failed}).")
    )
    print(headline, file=sys.stderr)
    print("\n".join(output), file=sys.stderr)
    return 1


# --- Private helpers ---


def _pyrefly_command(interpreter: str, preset: str, folders: List[str]) -> List[str]:
    config = _pyrefly_config()
    # Only an existing project config needs the additive flag introduced in Pyrefly 1.5.
    minimum = (1, 5, 0) if config is not None and folders else None
    command = [*tool_command("pyrefly", minimum=minimum), "check", "--python-interpreter-path", interpreter]
    if config is None:
        command.append("code/**/*.py")
        for folder in (*EXCLUDED, *folders):
            command.extend(("--project-excludes", f"{folder}/**"))
        if preset == "project":
            preset = "default"
    else:
        command.extend(("--config", str(config)))
        for folder in folders:
            pattern = (PROJECT_ROOT / folder).as_posix()
            command.extend(("--extend-project-excludes", f"{pattern}/**"))
    if preset != "project":
        command.extend(("--preset", preset))
    return command


def _pyrefly_config() -> Optional[Path]:
    for directory in (PROJECT_ROOT, PROJECT_ROOT / "code"):
        config = directory / "pyrefly.toml"
        if config.is_file():
            return config
        pyproject = directory / "pyproject.toml"
        if pyproject.is_file() and re.search(r"(?m)^\s*\[tool\.pyrefly[.\]]", pyproject.read_text(encoding="utf-8")):
            return pyproject
    return None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("interpreter")
    parser.add_argument("ruff", choices=("True", "False"))
    parser.add_argument("pyrefly_preset")
    parser.add_argument("--ruff-select", default="")
    parser.add_argument("--allow-warnings", action="store_true", help="let Pyrefly pass with only warnings")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--ci", action="store_const", const=None, dest="action")
    mode.add_argument("--working", action="store_const", const=None, dest="action")
    mode.add_argument("--pushing", action="store_const", const="Push", dest="action")
    parser.set_defaults(action="Commit")
    args = parser.parse_args()
    raise SystemExit(
        main(
            args.interpreter,
            args.ruff == "True",
            args.pyrefly_preset,
            action=args.action,
            ruff_select=args.ruff_select,
            allow_warnings=args.allow_warnings,
        )
    )
