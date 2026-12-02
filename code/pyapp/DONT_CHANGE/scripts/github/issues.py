"""Where the app's problem reports and feature requests go, and the address of a prefilled issue.

issue_repository in developer_settings.py names it; "" finds the GitHub repository of the project
folder's git remote "origin" by itself. GitHub gets the forms in .github/ISSUE_TEMPLATE (bug.yml,
feature.yml), whose fields are prefilled by name; any other issue form gets a title and a body.
"""

from __future__ import annotations

import re
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Dict, Iterable, List, Tuple, Union
from urllib.parse import quote

from pyapp.DONT_CHANGE import pyapp_settings as paths

# "owner/name" from https://github.com/owner/name(.git), git@github.com:owner/name.git or ssh://...
GITHUB_REMOTE = re.compile(r"github\.com[/:]([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+?)(?:\.git)?/?$", re.IGNORECASE)
REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
# GitHub (and most issue forms) reject addresses longer than about 8000 characters.
URL_LIMIT = 7500
# The issue form for each kind of report (files in .github/ISSUE_TEMPLATE).
TEMPLATES = {"bug": "bug.yml", "feature": "feature.yml", "either": "feedback.yml"}
# The field of each form that gets the user's own description.
DESCRIPTION_FIELDS = {"bug": "what-happened", "feature": "idea", "either": "what"}
# How many of the recent lines go into the issue itself (the address has room for little more);
# the full report goes to the clipboard or a file.
ISSUE_OUTPUT_LINES = 40


def origin_urls(root: str) -> List[str]:
    """The url(s) of the git remote "origin" of the repository in ``root``; [] without git or origin.

    Read from .git/config without Git, which may be missing.
    """
    try:
        config = (Path(root) / ".git" / "config").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    section = re.search(r'(?ms)^\s*\[remote\s+"origin"\]\s*$(.*?)(?=^\s*\[|\Z)', config)
    if section is None:
        return []
    return [url.strip('"') for url in re.findall(r"(?m)^\s*url\s*=\s*(.+?)\s*$", section.group(1))]


def detected_repository(root: str, program_name: str) -> str:
    """ "owner/name" of the project's GitHub remote; "" if there is none.

    An app cloned from the template that kept its remote would send its reports to PyApp-Template:
    that remote only counts for the template itself.
    """
    for url in origin_urls(root):
        match = GITHUB_REMOTE.search(url)
        if match:
            repository = f"{match.group(1)}/{match.group(2)}"
            if repository.lower() == paths.TEMPLATE_REPOSITORY.lower() and program_name != "PyApp-Template":
                return ""
            return repository
    return ""


def issue_target(s: Union[ModuleType, SimpleNamespace]) -> Tuple[str, str]:
    """("github", "owner/name"), ("url", an issue form's address), or ("", "") when there is nowhere to report."""
    value = (s.issue_repository or "").strip()
    if value.lower().startswith(("https://", "http://")):
        return "url", value
    if REPOSITORY.fullmatch(value):
        return "github", value
    if value:
        return "", ""  # validate() reports the setting
    detected = detected_repository(str(Path(paths.BACKEND_DIR).parents[1]), s.program_name)
    return ("github", detected) if detected else ("", "")


def new_issue_url(
    s: Union[ModuleType, SimpleNamespace], kind: str, title: str = "", fields: Union[Dict[str, str], None] = None
) -> str:
    """The address of a new, prefilled issue; "" when there is nowhere to report.

    Parameters
    ----------
    s
        The developer settings (issue_repository, program_name).
    kind
        "bug" or "feature": which GitHub form opens.
    title
        The issue's title.
    fields
        {form field id: text}, e.g. {"log": ...}. The last field is shortened if the address gets too
        long. Any other issue form gets them, one after the other, as its body.
    """
    target, where = issue_target(s)
    if not target:
        return ""
    values = dict(fields or {})
    if target == "github":
        base = f"https://github.com/{where}/issues/new?template={TEMPLATES[kind]}"
    else:
        base = where + ("&" if "?" in where else "?")
        values = {"body": "\n\n".join(values.values())} if values else {}

    def address() -> str:
        parts = ([f"title={quote(title)}"] if title else []) + [f"{key}={quote(text)}" for key, text in values.items()]
        return base + ("&" if target == "github" and parts else "") + "&".join(parts)

    last = list(values)[-1] if values else ""
    while last and len(address()) > URL_LIMIT and len(values[last]) > 200:
        values[last] = values[last][: int(len(values[last]) * 0.8)].rstrip() + "\n... (shortened)"
    return address()


def problem_report(
    kind: str,
    *,
    system: Dict[str, str],
    output: List[str],
    private: Iterable[str] = (),
    lines: int = 0,
) -> str:
    """The text shared with an issue: system lines and the last ``lines`` printed lines (all: 0), cleaned.

    Secrets, home folders, e-mail addresses, this PC's and user's names and the ``private`` values
    are removed (leak_patterns.clean_text) before anything leaves this function.
    """
    from pyapp.DONT_CHANGE.scripts.standalone.leak_patterns import clean_text

    parts = ["\n".join(f"{label}: {value}" for label, value in system.items())] if system else []
    shown = output[-lines:] if lines else output
    if kind != "feature" and shown:
        parts.append("Last output:\n" + "\n".join(shown))
    return clean_text("\n\n".join(parts), private)
