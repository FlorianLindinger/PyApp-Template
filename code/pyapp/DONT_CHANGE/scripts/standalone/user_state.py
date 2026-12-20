"""Versioned JSON settings shared by launcher runs and compiled apps."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import tempfile
import uuid
from contextlib import nullcontext
from dataclasses import dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, ContextManager, Dict, Mapping, Optional, Protocol, Sequence, Tuple

from .file_tools import FileLock, atomic_json, sanitize_filename

Values = Dict[str, object]
Migration = Callable[[Values], Values]
Choose = Callable[[str, Sequence[str]], int]

STATE_MODES = ("prompt", "installed", "portable", "prefer_installed", "prefer_portable")
_PROMPT_RESOLVED = "prompt:"


@dataclass(frozen=True)
class StatePaths:
    """The two profile directories and the requested storage mode."""

    portable: Path
    installed: Path
    mode: str

    @property
    def active(self) -> Path:
        if self.mode == "installed":
            return self.installed
        if self.mode == "portable":
            return self.portable
        raise ValueError("Open the profile to select a location for this mode.")

    @property
    def alternate(self) -> Path:
        return self.portable if self.active == self.installed else self.installed


class _QtMainWindow(Protocol):
    def saveGeometry(self) -> Any: ...
    def restoreGeometry(self, geometry: Any) -> bool: ...
    def saveState(self, version: int) -> Any: ...
    def restoreState(self, state: Any, version: int) -> bool: ...


@dataclass(frozen=True)
class _Profile:
    schema: int
    values: Values
    revision: str
    saved_at: str
    app_version: str
    seen_alternate: str = ""


class UserStateCancelled(RuntimeError):
    """The user closed a profile selection dialog without choosing an action."""


class UserState:
    """An open profile. Edit values and call save() once the app is ready to persist them."""

    def __init__(
        self, path: Path, values: Values, schema: int, app_version: str, current: Optional[_Profile], seen: str
    ) -> None:
        self.path = path
        self.values = values
        self._schema = schema
        self._version = app_version
        self._current = current
        self._seen = seen

    def save(self) -> None:
        """Save atomically, raising if another instance changed the profile since it was opened."""
        with _lock(self.path):
            self._check_current()
            profile = _Profile(
                self._schema,
                self.values,
                uuid.uuid4().hex,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                self._version,
                self._seen,
            )
            # Validate and detach from the app's mutable values before replacing anything.
            profile = _decode(json.loads(json.dumps(profile.__dict__, allow_nan=False)))
            current = self._current
            if (
                current is not None
                and current.schema == profile.schema
                and current.values == profile.values
                and current.seen_alternate == profile.seen_alternate
            ):
                return
            _write(self.path, profile)
            self._current = profile

    def backup(self) -> Optional[Path]:
        """Keep the saved profile before replacing an incompatible window layout."""
        with _lock(self.path):
            self._check_current()
            return _backup(self.path, self._current)

    def save_qt_window(self, window: _QtMainWindow, layout_version: int = 1, *, key: str = "window") -> None:
        """Put a QMainWindow's geometry and dock layout in values. Call save() to write them."""
        geometry = _encode(window.saveGeometry())
        layout = _encode(window.saveState(layout_version))
        self.values[key] = {"geometry": geometry, "layout": layout}

    def restore_qt_window(
        self, window: _QtMainWindow, layout_version: int = 1, *, key: str = "window"
    ) -> Optional[bool]:
        """Restore geometry and layout independently. None means this window has no saved layout."""
        if key not in self.values:
            return None
        value = self.values[key]
        restored = False
        if isinstance(value, dict):
            geometry = window.saveGeometry()
            layout = window.saveState(layout_version)
            geometry_ok = _restore(value.get("geometry"), geometry, window.restoreGeometry)
            layout_ok = _restore(value.get("layout"), layout, lambda data: window.restoreState(data, layout_version))
            restored = geometry_ok and layout_ok
        if not restored:
            self.backup()
        return restored

    def _check_current(self) -> None:
        if _read(self.path) != self._current:
            raise RuntimeError(f"User state changed in another instance. Reopen it before saving: {self.path}")


def valid_id(value: object) -> bool:
    """Whether a setting can identify an app or explicitly disable user state."""
    return isinstance(value, str) and (value == "" or bool(value.strip()))


def locations(app_id: str, mode: str, generated_dir: Path) -> StatePaths:
    """Resolve the portable and per-user profile roots for an app."""
    if not app_id or not valid_id(app_id):
        raise ValueError("Set user_state_id to a stable app ID before using user state.")
    if mode not in STATE_MODES:
        raise ValueError("user_state_mode must be " + ", ".join(STATE_MODES) + ".")
    folder = _folder_id(app_id)
    local = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    return StatePaths(generated_dir / "app-data" / folder, local / "PyApp" / "app-data" / folder, mode)


def open_state(
    paths: StatePaths,
    schema_version: int,
    app_version: str,
    defaults: Optional[Mapping[str, object]],
    migrations: Optional[Mapping[int, Migration]],
    choose: Optional[Choose],
) -> UserState:
    """Open the configured profile, prompting for an import, reset or conflict when needed."""
    if type(schema_version) is not int or schema_version < 1:
        raise ValueError("schema_version must be a positive integer.")
    optional_alternate = paths.mode.startswith("prefer_")
    if paths.mode == "prompt":
        local_file, installed_file = paths.portable / "state.json", paths.installed / "state.json"
        local = _read(local_file)
        same_path = local_file.resolve() == installed_file.resolve()
        installed = local if same_path else _read(installed_file)
        mode, selected, remember = (
            ("installed", installed, False) if same_path else _prompt_mode(paths, local, installed, choose)
        )
        paths = replace(paths, mode=mode)
        current, alternate = (installed, local) if mode == "installed" else (local, installed)
        seen = (
            _PROMPT_RESOLVED + alternate.revision
            if remember and alternate is not None
            else (current.seen_alternate if current else "")
        )
    else:
        paths = _prefer_writable(paths) if optional_alternate else paths
        same_path = (paths.active / "state.json").resolve() == (paths.alternate / "state.json").resolve()
        current = _read(paths.active / "state.json")
        alternate = None if same_path else _read_alternate(paths.alternate / "state.json", optional_alternate)
        selected, seen = _select(paths, current, alternate, choose)
    path, alternate_path = paths.active / "state.json", paths.alternate / "state.json"
    values: Values = dict(defaults or {})
    if selected is not None:
        try:
            values.update(_migrate(selected, schema_version, migrations or {}))
        except (TypeError, ValueError, KeyError) as error:
            _ask(f"The saved settings cannot be restored.\n\n{error}", ("Start fresh",), choose)
            selected = None

    state = UserState(path, values, schema_version, app_version, current, seen)
    # Persist decisions and migrated data before the app uses them. A blank new profile can wait
    # until the app has something to save.
    changed = selected is not current or (current is not None and current.schema != schema_version)
    if changed or seen != (current.seen_alternate if current else ""):
        with _lock(path):
            state._check_current()
            if not same_path and _read_alternate(alternate_path, optional_alternate) != alternate:
                raise RuntimeError(
                    f"Alternate user state changed. Reopen the profile to choose again: {alternate_path}"
                )
            if changed:
                _backup(path, current)
            state.save()
    return state


# --- Private helpers ---


def _folder_id(app_id: str) -> str:
    name = app_id.strip().lower()
    safe = sanitize_filename(name, max_length=80)
    if safe == name:
        return safe
    # Keep names such as "A/B" distinct from a literal "A_B" and avoid truncation collisions.
    suffix = hashlib.sha256(name.encode("utf-8", errors="surrogatepass")).hexdigest()[:10]
    return f"{sanitize_filename(name, max_length=69)}-{suffix}"


def _prefer_writable(paths: StatePaths) -> StatePaths:
    first = "installed" if paths.mode == "prefer_installed" else "portable"
    preferred = replace(paths, mode=first)
    fallback = replace(paths, mode="portable" if first == "installed" else "installed")
    try:
        _check_writable(preferred.active)
    except OSError as first_error:
        try:
            _check_writable(fallback.active)
        except OSError as second_error:
            raise OSError(
                f"Neither profile location is writable.\n{preferred.active}: {first_error}\n"
                f"{fallback.active}: {second_error}"
            ) from second_error
        return fallback
    return preferred


def _check_writable(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryFile(dir=folder):
        pass
    try:
        with (folder / "state.json").open("r+b"):
            pass
    except FileNotFoundError:
        pass


def _read_alternate(path: Path, optional: bool) -> Optional[_Profile]:
    try:
        return _read(path)
    except OSError:
        if not optional:
            raise
        return None


def _lock(path: Path) -> ContextManager[object]:
    # The launcher, its GUI prompt and its EXE builds target Windows.
    return FileLock(path.with_suffix(".lock"), timeout=5) if os.name == "nt" else nullcontext()


def _decode(data: object) -> _Profile:
    if not isinstance(data, dict):
        raise TypeError("expected a JSON object")
    schema, values = data.get("schema"), data.get("values")
    if type(schema) is not int or schema < 1 or not isinstance(values, dict):
        raise ValueError("missing profile schema or values")
    revision = data.get("revision")
    saved_at = data.get("saved_at")
    version = data.get("app_version")
    seen = data.get("seen_alternate", "")
    if not (
        isinstance(revision, str)
        and revision
        and isinstance(saved_at, str)
        and isinstance(version, str)
        and isinstance(seen, str)
    ):
        raise ValueError("invalid profile metadata")
    return _Profile(schema, values, revision, saved_at, version, seen)


def _read(path: Path) -> Optional[_Profile]:
    try:
        return _decode(json.loads(path.read_text(encoding="utf-8")))
    except FileNotFoundError:
        return None
    except (TypeError, ValueError) as error:
        raise ValueError(f"Cannot read user state in {path}: {error}") from error


def _write(path: Path, profile: _Profile) -> None:
    atomic_json(path, profile.__dict__)


def _backup(path: Path, profile: Optional[_Profile]) -> Optional[Path]:
    if profile is None:
        return None
    backup = path.parent / "backups" / f"{uuid.uuid4().hex}.json"
    _write(backup, profile)
    return backup


def _select(
    paths: StatePaths, current: Optional[_Profile], alternate: Optional[_Profile], choose: Optional[Choose]
) -> Tuple[Optional[_Profile], str]:
    seen = current.seen_alternate if current is not None else ""
    if alternate is None or seen in (alternate.revision, _PROMPT_RESOLVED + alternate.revision):
        return current, seen

    if current is None:
        description = _describe(paths.alternate, alternate)
        choice = _ask(
            f"Previous settings are available.\n\n{description}", ("Import previous settings", "Start fresh"), choose
        )
        return (alternate if choice == 0 else None), alternate.revision

    if current.schema == alternate.schema and current.values == alternate.values:
        return current, alternate.revision

    local, per_user = (current, alternate) if paths.mode == "portable" else (alternate, current)
    description = (
        _conflict_text(paths, local, per_user) + f"\n\nYour choice will be saved in\n{paths.active / 'state.json'}"
    )
    choice = _ask(description, ("Use local", "Use per-user", "Start fresh"), choose)
    return (local, per_user, None)[choice], alternate.revision


def _prompt_mode(
    paths: StatePaths, local: Optional[_Profile], installed: Optional[_Profile], choose: Optional[Choose]
) -> Tuple[str, Optional[_Profile], bool]:
    """Return the destination, initial profile and whether to acknowledge the other revision."""
    if local is None and installed is None:
        choice = _ask(
            f"Choose where to save this app's settings.\n\nPer-user: {paths.installed}\nLocal: {paths.portable}",
            ("Use per-user", "Use local"),
            choose,
        )
        return ("installed" if choice == 0 else "portable"), None, False
    if local is None:
        return "installed", installed, False
    if installed is None:
        return "portable", local, False
    local_resolved = local.seen_alternate == _PROMPT_RESOLVED + installed.revision
    installed_resolved = installed.seen_alternate == _PROMPT_RESOLVED + local.revision
    if local_resolved != installed_resolved:
        return ("portable", local, False) if local_resolved else ("installed", installed, False)
    if local.schema == installed.schema and local.values == installed.values:
        return "installed", installed, False

    details = _conflict_text(paths, local, installed)
    choice = _ask(details, ("Use local once", "Use per-user once", "Overwrite...", "Start fresh..."), choose)
    if choice == 0:
        return "portable", local, False
    if choice == 1:
        return "installed", installed, False
    if choice == 2:
        direction = _ask(
            details + "\n\nChoose which profile to replace. The replaced profile will be backed up.",
            ("Local overwrites per-user", "Per-user overwrites local"),
            choose,
        )
        return ("installed", local, True) if direction == 0 else ("portable", installed, True)
    reset = _ask(
        details + "\n\nChoose which profile to reset. The old profile will be backed up.",
        ("Reset local", "Reset per-user"),
        choose,
    )
    return ("portable" if reset == 0 else "installed"), None, True


def _conflict_text(paths: StatePaths, local: _Profile, per_user: _Profile) -> str:
    difference = _differences(local.values, per_user.values)
    return (
        f"Local settings\n{_describe(paths.portable, local)}\n\n"
        f"Per-user settings\n{_describe(paths.installed, per_user)}\n\n"
        f"Different settings (local / per-user)\n{difference}"
    )


def _describe(folder: Path, profile: _Profile) -> str:
    version = profile.app_version or "unknown"
    return f"{folder / 'state.json'}\nSaved {profile.saved_at}\nApp version {version}, settings schema {profile.schema}"


def _differences(local: Values, installed: Values) -> str:
    absent = object()
    lines = []
    for key in sorted(local.keys() | installed.keys()):
        left, right = local.get(key, absent), installed.get(key, absent)
        if left != right:
            lhs = "(unset)" if left is absent else json.dumps(left, ensure_ascii=False)[:120]
            rhs = "(unset)" if right is absent else json.dumps(right, ensure_ascii=False)[:120]
            lines.append(f"{key}: {lhs} / {rhs}")
    return "\n".join(lines) or "(schema versions differ)"


def _ask(text: str, buttons: Sequence[str], choose: Optional[Choose]) -> int:
    if choose is None:
        from .text_dialog import show

        if os.name != "nt":
            raise RuntimeError(text)
        answer = show("App settings", text, buttons)
    else:
        answer = choose(text, buttons)
    if not 0 <= answer < len(buttons):
        raise UserStateCancelled("The user-state choice was cancelled. No settings were changed.")
    return answer


def _encode(data: Any) -> str:
    return base64.b64encode(bytes(data)).decode("ascii")


def _restore(value: object, default: Any, restore: Callable[[Any], bool]) -> bool:
    if isinstance(value, str):
        try:
            # Qt returns a QByteArray. Build the same type without importing a Qt binding.
            saved = type(default)(base64.b64decode(value, validate=True))
        except ValueError:
            return False
        if restore(saved):
            return True
        restore(default)
    return False


def _migrate(profile: _Profile, schema: int, migrations: Mapping[int, Migration]) -> Values:
    if profile.schema > schema:
        raise ValueError(f"Settings schema {profile.schema} is newer than this app supports ({schema}).")
    values = json.loads(json.dumps(profile.values))
    for version in range(profile.schema, schema):
        migrate = migrations.get(version)
        if migrate is None:
            raise ValueError(f"No settings migration from schema {version} to {version + 1}.")
        values = migrate(values)
        if not isinstance(values, dict):
            raise TypeError(f"The migration from schema {version} did not return a settings dictionary.")
    return values
