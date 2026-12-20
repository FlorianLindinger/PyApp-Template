"""Versioned profiles, release directories and GUI layout persistence."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from typing import Mapping, Optional
from unittest import mock

import project_location  # noqa: F401 - makes the launcher importable
from pyapp.DONT_CHANGE import app_api
from pyapp.DONT_CHANGE.scripts.standalone import user_state


class UserStateTests(unittest.TestCase):
    def setUp(self) -> None:  # pyrefly: ignore[missing-override-decorator]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.local = self.root / "portable" / "app-data" / "org.app"
        self.global_ = self.root / "installed" / "org.app"

    def open(
        self,
        mode: str = "installed",
        schema: int = 1,
        version: str = "1.0",
        *,
        defaults: Optional[Mapping[str, object]] = None,
        migrations: Optional[Mapping[int, user_state.Migration]] = None,
        choose: Optional[user_state.Choose] = None,
    ) -> user_state.UserState:
        paths = user_state.StatePaths(self.local, self.global_, mode)
        return user_state.open_state(paths, schema, version, defaults, migrations, choose)

    def test_application_upgrades_use_the_same_state_and_migrate_when_required(self):
        original = self.open()
        original.values["size"] = 10
        original.save()
        self.assertEqual(self.open(version="2.0").values, {"size": 10})
        updated = self.open(schema=2, version="3.0", migrations={1: lambda old: {"width": old["size"]}})
        self.assertEqual(updated.values, {"width": 10})
        (backup,) = tuple(original.path.parent.glob("backups/*.json"))
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8"))["values"], {"size": 10})
        saved = json.loads(updated.path.read_text(encoding="utf-8"))
        self.assertEqual((saved["schema"], saved["app_version"]), (2, "3.0"))

    def test_fresh_portable_copy_offers_import_without_moving_installed_data(self):
        installed = self.open()
        installed.values["color"] = "green"
        installed.save()
        previous = installed.path.read_bytes()
        captures = user_state.data_path(self.global_, "measurements/captures")
        (captures / "measurement").write_text("data", encoding="utf-8")

        choose = mock.Mock(return_value=0)
        portable = self.open("portable", choose=choose)
        self.assertEqual(portable.values, installed.values)
        self.assertEqual(choose.call_args.args[1], ("Import previous settings", "Start fresh"))
        self.assertEqual(installed.path.read_bytes(), previous)
        self.assertFalse(user_state.data_path(self.local, "measurements/captures", create=False).exists())
        self.assertEqual((captures / "measurement").read_text(encoding="utf-8"), "data")
        choose.reset_mock()
        self.assertEqual(self.open("portable", choose=choose).values, portable.values)
        choose.assert_not_called()

    def test_start_fresh_after_import_prompt_is_remembered(self):
        installed = self.open()
        installed.values["color"] = "green"
        installed.save()
        choose = mock.Mock(return_value=1)
        portable = self.open("portable", defaults={"color": "white"}, choose=choose)
        self.assertEqual(portable.values, {"color": "white"})
        self.assertEqual(self.open("portable", choose=choose).values, {"color": "white"})
        choose.assert_called_once()

    def test_conflict_describes_both_sources_and_prompts_again_only_after_new_changes(self):
        local = self.open("portable", version="1.1")
        local.values["color"] = "green"
        local.save()
        per_user = self.open(version="1.2", choose=lambda *_: 1)
        per_user.values["color"] = "blue"
        per_user.save()
        choose = mock.Mock(return_value=1)
        chosen = self.open("portable", choose=choose)
        self.assertEqual(chosen.values, {"color": "blue"})
        text, choices = choose.call_args.args
        self.assertEqual(choices, ("Use local", "Use per-user", "Start fresh"))
        for expected in (str(local.path), str(per_user.path), "Saved ", "App version 1.1", "App version 1.2", "color:"):
            self.assertIn(expected, text)
        self.assertEqual(len(list(local.path.parent.glob("backups/*.json"))), 1)
        self.open("portable", choose=choose)
        choose.assert_called_once()
        per_user.values["color"] = "yellow"
        per_user.save()
        self.assertEqual(self.open("portable", choose=choose).values, {"color": "yellow"})
        self.assertEqual(choose.call_count, 2)

    def test_unknown_schema_can_be_cancelled_or_reset_without_losing_previous_settings(self):
        latest = self.open(schema=3)
        latest.values["future_option"] = True
        latest.save()
        previous = latest.path.read_bytes()
        with self.assertRaisesRegex(RuntimeError, "cancelled"):
            self.open(choose=lambda *_: -1)
        self.assertEqual(latest.path.read_bytes(), previous)
        fallback = self.open(defaults={"size": 3}, choose=lambda *_: 0)
        self.assertEqual(fallback.values, {"size": 3})
        (backup,) = tuple(latest.path.parent.glob("backups/*.json"))
        self.assertEqual(json.loads(backup.read_text(encoding="utf-8"))["values"], {"future_option": True})

    def test_concurrent_save_does_not_replace_another_instances_settings(self):
        first, second = self.open(), self.open()
        first.values["size"] = 10
        first.save()
        second.values["size"] = 20
        with self.assertRaisesRegex(RuntimeError, "another instance"):
            second.save()
        self.assertEqual(self.open().values, {"size": 10})

    def test_declared_folders_and_compiled_portable_root_use_the_outer_exe_directory(self):
        compiled = mock.Mock(
            INFO={
                "version": "2",
                "user_state_id": "org.app",
                "user_state_mode": "portable",
                "user_data_dirs": {"captures": "measurement/captures"},
            },
            user_state_root=mock.Mock(return_value=self.root / "portable"),
        )
        with mock.patch.object(app_api, "_compiled_program", return_value=compiled), mock.patch.dict(
            "os.environ", {"LOCALAPPDATA": str(self.root / "user")}
        ):
            state = app_api.open_user_state()
            if state is None:
                self.fail("The compiled app unexpectedly has no state profile.")
            self.assertEqual(state.path, self.local / "state.json")
            self.assertEqual(app_api.user_data_path("captures"), self.local / "data" / "measurement" / "captures")
            with self.assertRaisesRegex(ValueError, "No directory"):
                app_api.user_data_path("../other")
        for path in ("../outside", r"C:\capture", "CON", "nested/."):
            self.assertFalse(user_state.valid_data_dirs({"captures": path}))
            with self.assertRaisesRegex(ValueError, "Invalid"):
                user_state.data_path(self.local, path)

    def test_qt_dock_version_mismatch_restores_geometry_and_preserves_original_snapshot(self):
        state = self.open()
        original = _ExampleWindow(b"position", b"docks")
        state.save_qt_window(original, layout_version=1)
        state.save()
        restored = _ExampleWindow(b"default-position", b"default-docks")
        self.assertTrue(state.restore_qt_window(restored, layout_version=1))
        self.assertEqual((restored.geometry, restored.docks), (b"position", b"docks"))

        restored = _ExampleWindow(b"default-position", b"default-docks")
        self.assertFalse(state.restore_qt_window(restored, layout_version=2))
        self.assertEqual((restored.geometry, restored.docks), (b"position", b"default-docks"))
        self.assertEqual(len(list(state.path.parent.glob("backups/*.json"))), 1)


class _ExampleWindow:
    def __init__(self, geometry: bytes, docks: bytes) -> None:
        self.geometry = geometry
        self.docks = docks

    def saveGeometry(self) -> bytes:
        return self.geometry

    def restoreGeometry(self, geometry: bytes) -> bool:
        self.geometry = geometry
        return True

    def saveState(self, version: int) -> bytes:
        return bytes([version]) + self.docks

    def restoreState(self, state: bytes, version: int) -> bool:
        self.docks = state[1:]
        return state[0] == version
