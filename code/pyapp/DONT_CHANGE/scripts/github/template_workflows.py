"""Setup removes the template's own GitHub workflows from an app made from the template.

The files .github/workflows/pyapp-template-*.yml test the template itself. Every job in them is
skipped unless the GitHub repository is named PyApp-Template, so in an app they never do anything
and only clutter the repository. Setup deletes them only when that is certain:

- the repository is not the template or a fork of it (its "origin" remote is not named
  PyApp-Template; a folder without Git is an app, too),
- .github holds nothing but the workflows folder, and that folder nothing but these files,
- each file is byte for byte (apart from line endings) a version the template has published.

Otherwise, e.g. when the app added its own workflow or changed one of these files, everything
stays as it is.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Dict, FrozenSet, List

from pyapp.DONT_CHANGE.pyapp_settings import SHORTCUT_OUTPUT_DIR

# SHA-256 of every published version, after replacing CRLF with LF (Git may check out either).
# Each version listed has "if: endsWith(github.repository, '/PyApp-Template')" in every job.
# After changing a workflow, add the hash that pyapp_tools/tests/src/test_template_workflows.py names.
KNOWN_TEMPLATE_WORKFLOWS: Dict[str, FrozenSet[str]] = {
    "pyapp-template-fresh-clone.yml": frozenset({"c3b666298677ba0fe3c8d0db1aa146c9515b5c329f238480f60855a05b6b6e1c"}),
    "pyapp-template-launcher-tests.yml": frozenset(
        {"eaa87bbe6d8bd9d189e76f98c6dab0d108112b1f6a3d8ea778f0132a0bf87b66"}
    ),
    "pyapp-template-monthly.yml": frozenset({"77ba8fbe239e18a5c4462fd7d50a83df26703573526dc20ebb11697bef032058"}),
}
# The same test as the workflows' own condition, but ignoring case and a ".git" ending.
TEMPLATE_REMOTE = re.compile(r"[/:]PyApp-Template(?:\.git)?/?$", re.IGNORECASE)


def workflow_hash(data: bytes) -> str:
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def is_template_repository(root: str) -> bool:
    """True for the template and its forks, and whenever that cannot be ruled out."""
    git = Path(root) / ".git"
    if not git.exists():
        return False  # a downloaded copy: an app
    if not git.is_dir():
        return True  # a worktree or submodule: its configuration is elsewhere, so keep everything
    if not (git / "config").is_file():
        return True
    from pyapp.DONT_CHANGE.scripts.github.issues import origin_urls

    # Read without Git, which may be missing: the url of [remote "origin"]; none: a local app repository.
    return any(TEMPLATE_REMOTE.search(url) for url in origin_urls(root))


def removable_template_workflows(root: str = SHORTCUT_OUTPUT_DIR) -> List[Path]:
    """The workflow files to delete, or [] when anything speaks against it."""
    github = Path(root) / ".github"
    workflows = github / "workflows"
    try:
        if not workflows.is_dir() or [entry.name for entry in github.iterdir()] != ["workflows"]:
            return []
        files = sorted(workflows.iterdir())
        if not files:
            return []
        for path in files:
            known = KNOWN_TEMPLATE_WORKFLOWS.get(path.name)
            if (
                known is None
                or not path.is_file()
                or path.is_symlink()
                or workflow_hash(path.read_bytes()) not in known
            ):
                return []
    except OSError:
        return []
    return [] if is_template_repository(root) else files


def remove_template_workflows(root: str = SHORTCUT_OUTPUT_DIR) -> List[str]:
    """Delete the template's own workflows from an app (see the module docstring); returns their names."""
    files = removable_template_workflows(root)
    removed: List[str] = []
    for path in files:
        try:
            path.unlink()
            removed.append(path.name)
        except OSError:
            break  # nothing else is touched; the next Setup tries again
    if removed and len(removed) == len(files):
        # Both folders are empty now: they held nothing else (checked above).
        try:
            (Path(root) / ".github" / "workflows").rmdir()
            (Path(root) / ".github").rmdir()
        except OSError:
            pass
    return removed
