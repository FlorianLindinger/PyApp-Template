"""Change the project's Python version or update its interpreter."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List, Optional

from pyapp.DONT_CHANGE.scripts.config import describe_python_request, edit_settings, python_version_problem, settings
from pyapp.DONT_CHANGE.scripts.console_tools import (
    ask,
    print_fields,
    print_heading,
    print_info,
    print_settings_diff,
    print_step,
    print_success,
)
from pyapp.DONT_CHANGE.scripts.dev_tools.common import confirm, prepare
from pyapp.DONT_CHANGE.scripts.env.pythons import (
    app_base_python,
    available_summary,
    find_python,
    interpreter_version,
    invalidate_runtime_cache,
    newest_allowed,
    newest_stable_minor,
    read_python_version_file,
    version_key,
    version_text,
)
from pyapp.DONT_CHANGE.scripts.env.uv import run_uv
from pyapp.DONT_CHANGE.scripts.env.venv import (
    build_venv,
    read_venv_config,
    refuse_mutation_while_running,
    switch_python,
)
from pyapp.DONT_CHANGE.scripts.errors import SettingsError
from pyapp.DONT_CHANGE.scripts.standalone.python_request import loose_clauses, uv_request

CANCEL_WORDS = ("q", "quit", "n", "no", "cancel")


def cmd_change_python(arguments: List[str]) -> None:
    """Set a new python_version and migrate the project to it."""
    project_settings = settings()
    current = read_python_version_file()
    print_heading("Change Python")
    print_fields(
        [
            ("Project Python", current or "(not set up yet)"),
            ("python_version", describe_python_request(project_settings.python_version)),
        ]
    )
    print_info(available_summary(project_settings))
    new = (
        arguments[0]
        if arguments
        else ask('New python_version (e.g. "3.13", "3.14t", "3.12-3.14", empty = newest stable, q = cancel):')
        .strip()
        .strip('"')
    )
    # Enter already means "newest stable", so cancelling needs a word of its own.
    if not arguments and new.lower() in CANCEL_WORDS:
        print_info("Nothing was changed.")
        return
    problem = python_version_problem(new)
    if problem:
        raise SettingsError(problem)
    print_settings_diff(edit_settings({"python_version": new}))
    if not new:
        print_info(
            "python_version is now empty (newest stable, chosen once). Use update_python to move to a newer Python."
        )
        return
    prepare()  # offers the migration menu because the setting now differs from pyapp/generated/.python-version


def cmd_update_python(_arguments: List[str]) -> None:
    """Update to the newest patch release of the project's Python (or newer minor, if allowed).

    With an empty or loose python_version ("3", ">=3.12", "3.12-3.14") also a newer minor version it allows."""
    project_settings = settings()
    prepare(project_settings)
    current = read_python_version_file()
    if not project_settings.python_version:
        newest: Optional[str] = newest_stable_minor(project_settings)
    elif loose_clauses(project_settings.python_version) is not None:
        newest = newest_allowed(project_settings.python_version, project_settings)
    else:
        newest = None
    if (
        newest
        and current
        and newest != current
        and version_key(newest) > version_key(current)
        and confirm(f"Python {newest} is available (the project uses {current}). Switch now?")
    ):
        switch_python(newest, s=project_settings)
        return
    request = uv_request(current or project_settings.python_version)
    print_step(f"Updating Python {request} to its newest patch release...")
    run_uv(["python", "install", "--upgrade", request], cwd=tempfile.gettempdir())
    newest_exe = find_python(request, project_settings)
    in_use = str(Path(read_venv_config().get("home", "")) / "python.exe")
    current_version = interpreter_version(in_use) if Path(in_use).is_file() else None
    if newest_exe and current_version != interpreter_version(newest_exe):
        refuse_mutation_while_running()
        build_venv(newest_exe, locked=True, s=project_settings)
    invalidate_runtime_cache()
    print_success(f"Python {version_text(interpreter_version(newest_exe or app_base_python()))} is ready.")
