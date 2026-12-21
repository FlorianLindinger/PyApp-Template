"""update-app: other releases replace only the app's own files, and every way back works."""

from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from typing import Dict, List, Optional
from unittest import mock

import project_location  # noqa: F401 - makes the launcher importable
from pyapp.DONT_CHANGE.scripts.actions import check_for_updates
from pyapp.DONT_CHANGE.scripts.dev_tools import update_app
from pyapp.DONT_CHANGE.scripts.errors import SetupError
from pyapp.DONT_CHANGE.scripts.github import update_check
from pyapp.DONT_CHANGE.scripts.standalone import app_files

SETTINGS = app_files.MARKER
VERSION_1 = {
    SETTINGS: 'program_name = "App"\napp_version = "1.0.0"\n',
    "code/main.py": "print(1)\n",
    "code/old/module.py": "OLD = 1\n",
    "code/presets/a.json": "{}\n",
    "code/notes.txt": "shipped\n",
}
VERSION_2 = {
    SETTINGS: 'program_name = "App"\napp_version = "2.0.0"\n',
    "code/main.py": "print(2)\n",
    "code/new/module.py": "NEW = 1\n",
    "code/presets/a.json": '{"v": 2}\n',
    "code/notes.txt": "shipped\n",
}
# What an app folder collects that no release contains.
USER_FILES = {
    "code/settings.py": "volume = 3\n",
    "code/pyapp/generated/app-data/org.app/gui-state.json": "{}",
    "code/pyapp/logs/run.log": "log",
    "code/my data/measurement.csv": "1,2",
    "code/old/mine.txt": "keep",
}


class _Project(unittest.TestCase):
    def setUp(self) -> None:  # pyrefly: ignore[missing-override-decorator]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name).resolve()
        self.root = self.folder / "my app"
        self.backup = self.root / "code/pyapp/generated/backups/app-1"
        self.write({**VERSION_1, **USER_FILES})
        self.old = self.release("v1.zip", VERSION_1)
        self.new = self.release("v2.zip", VERSION_2)

    def write(self, files: Dict[str, str]) -> None:
        for name, text in files.items():
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            (self.root / name).write_bytes(text.encode())

    def release(self, name: str, files: Dict[str, str], top: str = "owner-app-123/") -> app_files.Release:
        with zipfile.ZipFile(self.folder / name, "w") as bundle:
            for path, text in files.items():
                bundle.writestr(top + path, text)
        return app_files.Release(self.folder / name)

    def contents(self) -> Dict[str, str]:
        """Every file of the project except the launcher's own records."""
        found = {path.relative_to(self.root).as_posix(): path for path in self.root.rglob("*") if path.is_file()}
        kept = ("code/pyapp/generated/backups/", "code/pyapp/generated/update/", "code/pyapp/generated/app_files")
        return {name: path.read_bytes().decode() for name, path in found.items() if not name.startswith(kept)}

    def apply(self, release: app_files.Release, plan: app_files.Plan) -> None:
        app_files.apply_update(self.root, release, plan.steps, self.backup, {"from": "1.0.0", "to": "2.0.0"})


class AppFilesTests(_Project):
    def test_update_undo_and_downgrade_change_only_shipped_files(self):
        plan = app_files.plan_update(self.root, self.old.files, self.new.files)
        self.assertEqual((plan.modified, plan.kept), ([], []))
        self.apply(self.new, plan)
        self.assertEqual(self.contents(), {**VERSION_2, **USER_FILES})
        self.assertFalse((self.root / "code/old/module.py").exists())

        app_files.restore(self.backup)
        self.assertEqual(self.contents(), {**VERSION_1, **USER_FILES})
        app_files.restore(self.backup)
        self.assertEqual(self.contents(), {**VERSION_1, **USER_FILES})

        self.write(VERSION_2)
        (self.root / "code/old/module.py").unlink()
        self.backup = self.backup.with_name("app-2")
        self.apply(self.old, app_files.plan_update(self.root, self.new.files, self.old.files))
        self.assertEqual(self.contents(), {**VERSION_1, **USER_FILES})
        self.assertFalse((self.root / "code/new").exists())

    def test_changed_files_are_reported_and_keep_patterns_win(self):
        self.write({"code/main.py": "mine\n", "code/old/module.py": "mine\n", "code/presets/a.json": "mine\n"})
        plan = app_files.plan_update(self.root, self.old.files, self.new.files, ["code\\presets"])
        self.assertEqual(plan.modified, ["code/main.py"])
        self.assertEqual(sorted(plan.kept), ["code/old/module.py", "code/presets/a.json"])
        self.apply(self.new, plan)
        self.assertEqual((self.root / "code/presets/a.json").read_text(), "mine\n")
        app_files.restore(self.backup)
        self.assertEqual((self.root / "code/main.py").read_text(), "mine\n")

    def test_a_new_shipped_file_replaces_the_users_file_of_that_name_with_a_backup(self):
        self.write({"code/new/module.py": "the user's own\n"})
        plan = app_files.plan_update(self.root, self.old.files, self.new.files)
        self.assertEqual(plan.modified, ["code/new/module.py"])
        self.apply(self.new, plan)
        self.assertEqual((self.root / "code/new/module.py").read_bytes(), VERSION_2["code/new/module.py"].encode())
        app_files.restore(self.backup)
        self.assertEqual((self.root / "code/new/module.py").read_bytes(), b"the user's own\n")

    def test_read_only_and_hidden_files_are_updated(self):
        changed = [self.root / name for name in ("code/main.py", "code/old/module.py")]
        for path in changed:
            path.chmod(0o444)
            if os.name == "nt":
                subprocess.run(["attrib", "+h", str(path)], check=True)  # noqa: S603, S607
        self.apply(self.new, app_files.plan_update(self.root, self.old.files, self.new.files))
        self.assertEqual(self.contents(), {**VERSION_2, **USER_FILES})

    @unittest.skipUnless(os.name == "nt", "Windows locks open files")
    def test_a_file_in_use_puts_everything_back(self):
        before = self.contents()
        plan = app_files.plan_update(self.root, self.old.files, self.new.files)
        with (self.root / "code/old/module.py").open("rb"), mock.patch.multiple(
            app_files, ATTEMPTS=2, DELAY_SECONDS=0
        ), self.assertRaises(PermissionError):
            self.apply(self.new, plan)
        self.assertEqual(self.contents(), before)

    def test_without_the_installed_release_nothing_is_removed(self):
        plan = app_files.plan_update(self.root, None, self.new.files)
        self.assertNotIn("remove", {step.action for step in plan.steps})

    def test_a_failure_puts_everything_back(self):
        before = self.contents()
        real_write = app_files._write

        def write(target: Path, contents: bytes) -> None:
            if target.name == "a.json" and contents != VERSION_1["code/presets/a.json"].encode():
                raise PermissionError("in use")
            real_write(target, contents)

        with mock.patch.object(app_files, "_write", write), self.assertRaises(PermissionError):
            self.apply(self.new, app_files.plan_update(self.root, self.old.files, self.new.files))
        self.assertEqual(self.contents(), before)
        self.assertEqual(app_files.read_record(self.backup)["state"], "restored")

    def test_an_interrupted_update_is_restored_by_the_copy_in_the_backup(self):
        before = self.contents()
        # The process ends in the middle, as in a power cut: no exception handler runs.
        code = (
            "import os, sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; import app_files as a\n"
            "write, done = a._write, []\n"
            "def stop(target, contents):\n"
            "    if len(done) == 2: os._exit(9)\n"
            "    done.append(1); write(target, contents)\n"
            "a._write = stop; root, old, new, backup = map(Path, sys.argv[2:]); release = a.Release(new)\n"
            "plan = a.plan_update(root, a.Release(old).files, release.files)\n"
            "a.apply_update(root, release, plan.steps, backup, {'from': '1.0.0'})\n"
        )
        paths = [Path(app_files.__file__).parent, self.root, self.old.archive, self.new.archive, self.backup]
        ended = subprocess.run([sys.executable, "-B", "-c", code, *map(str, paths)], check=False)  # noqa: S603
        self.assertEqual(ended.returncode, 9)
        self.assertNotEqual(self.contents(), before)
        self.assertEqual(app_files.read_record(self.backup)["state"], "applying")
        self.assertIn(b"app_files.py", (self.backup / app_files.RESTORE_FILE).read_bytes())

        restored = subprocess.run(  # noqa: S603
            [sys.executable, "-I", "-B", str(self.backup / "app_files.py"), str(self.backup)],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(restored.returncode, 0, restored.stdout + restored.stderr)
        self.assertEqual(self.contents(), before)

    def test_restore_keeps_a_copy_of_later_changes(self):
        self.apply(self.new, app_files.plan_update(self.root, self.old.files, self.new.files))
        self.write({"code/main.py": "edited later\n"})
        app_files.restore(self.backup)
        self.assertEqual((self.root / "code/main.py").read_text(), "print(1)\n")
        self.assertEqual((self.backup / app_files.CHANGED_LATER / "code/main.py").read_text(), "edited later\n")

    def test_a_file_changed_after_the_preview_stops_the_update(self):
        plan = app_files.plan_update(self.root, self.old.files, self.new.files)
        self.write({"code/main.py": "changed\n"})
        with self.assertRaisesRegex(OSError, "changed since the preview"):
            self.apply(self.new, plan)
        self.assertFalse(self.backup.exists())

    def test_unsafe_or_foreign_archives_are_refused(self):
        for number, name in enumerate(("../outside.py", "code/../../outside.py", "C:/x.py", ".git/hooks/pre-commit")):
            with self.subTest(name=name), self.assertRaisesRegex(OSError, "Unsafe path"):
                self.release(f"bad{number}.zip", {**VERSION_2, name: "x"})
        with self.assertRaisesRegex(OSError, "not a release of an app"):
            self.release("other.zip", {"readme.txt": "x"})


class UpdateCommandTests(_Project):
    """The tool around it, in a temporary project."""

    def setUp(self) -> None:  # pyrefly: ignore[missing-override-decorator]
        super().setUp()
        generated = self.root / "code/pyapp/generated"
        self.settings = types.SimpleNamespace(
            program_name="App", app_version="1.0.0", keep_on_update=[], user_settings_path="..\\settings.py"
        )
        for target in (
            mock.patch.multiple(
                update_app,
                PROJECT_ROOT=self.root,
                UPDATE_DIR=generated / "update",
                BACKUP_DIR=generated / "backups",
                SHIPPED_PATH=generated / "app_files.json",
                settings=lambda: self.settings,
                refuse_mutation_while_running=mock.DEFAULT,
                confirm=mock.Mock(return_value=True),
                _self_contained_settings=mock.Mock(return_value={}),
                _user_files=mock.Mock(return_value=[self.root / "code/settings.py"]),
                _download=self.download,
            ),
            mock.patch.object(update_app.paths, "BACKEND_DIR", str(self.root / "code/pyapp")),
            mock.patch.object(update_app, "update_repository", return_value="owner/app"),
            mock.patch.object(update_app, "fetch_releases", return_value=(self.releases("2.0.0", "1.0.0"), "")),
        ):
            target.start()
            self.addCleanup(target.stop)

    def releases(self, *versions: str) -> List[Dict[str, object]]:
        return [
            {"version": v, "tag": f"v{v}", "date": "2026-01-01", "url": "", "notes": "", "prerelease": "rc" in v}
            for v in versions
        ]

    def download(self, _repository: str, tag: str, target: Path) -> None:
        source = {"v1.0.0": self.old, "v2.0.0": self.new}.get(tag)
        if source is None:
            raise SetupError("no such release")
        target.write_bytes(source.archive.read_bytes())

    def run_tool(self, *arguments: str, setup_code: int = 0) -> str:
        """update-app, then its second window in this process."""
        with mock.patch.object(update_app.subprocess, "Popen") as window, mock.patch.object(
            update_app.subprocess, "run", return_value=types.SimpleNamespace(returncode=setup_code)
        ), mock.patch("builtins.input", return_value=""), contextlib.redirect_stdout(io.StringIO()) as output:
            update_app.cmd_update_app(list(arguments))
            if window.called:
                job = Path(window.call_args.args[0][6])
                self.code = update_app.run_job(job, 0, lambda _title, _state: None)
        return output.getvalue()

    def test_update_downgrade_and_undo_from_the_command(self):
        self.run_tool()
        self.assertEqual(self.contents(), {**VERSION_2, **USER_FILES})
        (backup,) = (self.root / "code/pyapp/generated/backups").iterdir()
        self.assertEqual((backup / "user data/settings.py").read_text(), USER_FILES["code/settings.py"])
        self.assertFalse(any((self.root / "code/pyapp/generated/update").iterdir()))

        self.settings.app_version = "2.0.0"
        self.assertIn("latest version", self.run_tool())
        with mock.patch.object(update_app.time, "strftime", return_value="app-999999999999"):
            shown = self.run_tool("1.0.0")
        self.assertIn("(older)", shown)
        self.assertIn("cannot update itself", shown)
        self.assertEqual(self.contents(), {**VERSION_1, **USER_FILES})

        self.settings.app_version = "1.0.0"
        self.run_tool("--undo")
        self.assertEqual(self.contents(), {**VERSION_2, **USER_FILES})
        recorded = json.loads((self.root / "code/pyapp/generated/app_files.json").read_text())
        self.assertEqual((recorded["version"], recorded["files"]), ("2.0.0", self.new.files))

    def test_check_no_and_git_checkouts_change_nothing(self):
        before = self.contents()
        self.assertIn("Nothing was changed", self.run_tool("--check"))
        with mock.patch.object(update_app, "confirm", return_value=False):
            self.run_tool("2.0.0")
        with self.assertRaisesRegex(SetupError, "no release 3.0"):
            self.run_tool("3.0")
        (self.root / ".git").mkdir()
        with self.assertRaisesRegex(SetupError, "Git checkout"):
            self.run_tool()
        self.assertEqual(self.contents(), before)

    def test_the_settings_file_stays_when_a_release_ships_one(self):
        self.new = self.release("v2-settings.zip", {**VERSION_2, "code/settings.py": "volume = 0\n"})
        self.assertIn("Left as they are", self.run_tool())
        self.assertEqual((self.root / "code/settings.py").read_text(), USER_FILES["code/settings.py"])

    def test_a_portable_copy_stays_self_contained(self):
        with mock.patch.object(
            update_app, "_self_contained_settings", return_value={"uv_prefer": "local"}
        ), mock.patch.object(update_app, "edit_settings") as edit:
            self.run_tool()
        edit.assert_called_once_with({"uv_prefer": "local"})

    def test_an_app_started_meanwhile_stops_the_second_window(self):
        before = self.contents()
        with mock.patch.object(update_app, "refuse_mutation_while_running", side_effect=[None, SetupError("running")]):
            self.assertIn("previous version is in place", self.run_tool())
        self.assertEqual((self.code, self.contents()), (1, before))

    def test_a_test_version_is_not_offered_as_the_newest(self):
        releases = self.releases("2.0.0rc1", "1.0.0")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertIsNone(update_app._find(releases, "1.0.0", None))
            self.assertEqual(update_app._find(releases, "1.0.0", "2.0.0rc1"), releases[0])


class ReleaseListTests(unittest.TestCase):
    def test_releases_are_sorted_and_drafts_and_other_tags_left_out(self):
        items = [
            {"tag_name": "v1.2.0", "published_at": "2026-02-03T00:00:00Z", "body": None},
            {"tag_name": "nightly"},
            {"tag_name": "v3.0.0", "draft": True},
            {"tag_name": "v1.10.0", "prerelease": True},
        ]
        answer = mock.MagicMock()
        answer.__enter__.return_value.read.return_value = json.dumps(items).encode()
        with mock.patch("urllib.request.urlopen", return_value=answer):
            releases, problem = update_check.fetch_releases("owner/app")
        self.assertEqual(problem, "")
        self.assertEqual([(r["version"], r["prerelease"]) for r in releases], [("1.10.0", True), ("1.2.0", False)])
        self.assertEqual(update_check.fetch_releases("../x")[0], [])

    def answer_with(self, answer: str, problem: str, url: Optional[str]) -> mock.Mock:
        """The Check for updates window with one answer; returns the mock of update-app."""
        found = ("App 2.0 is available", "You have version 1.0.", url, True, "")
        with mock.patch.object(
            check_for_updates, "settings", return_value=types.SimpleNamespace(program_name="App")
        ), mock.patch.object(check_for_updates, "_check", return_value=found), mock.patch.object(
            update_app, "install_problem", return_value=problem
        ), mock.patch.object(update_app, "cmd_update_app") as install, mock.patch(
            "pyapp.DONT_CHANGE.scripts.console_tools.ask", return_value=answer
        ), mock.patch("pyapp.DONT_CHANGE.scripts.console_tools.set_terminal_icon"), mock.patch(
            "pyapp.DONT_CHANGE.scripts.console_tools.set_terminal_app_id"
        ), mock.patch("os.startfile", create=True) as page, contextlib.redirect_stdout(io.StringIO()):
            check_for_updates.main()
        install.page = page
        return install

    def test_change_version_lists_the_releases_and_a_git_checkout_only_shows_them(self):
        for problem, option in (("", "--choose"), ("This folder is a Git checkout.", "--list")):
            with self.subTest(problem=problem), mock.patch.object(sys, "argv", ["check_for_updates.py", "choose"]):
                self.answer_with("", problem, None).assert_called_once_with([option])

    def test_check_for_updates_can_install_choose_or_open_the_page(self):
        url = "https://github.com/owner/app/releases/tag/v2.0"
        self.answer_with("i", "", url).assert_called_once_with([])
        self.answer_with("v", "", url).assert_called_once_with(["--choose"])
        self.answer_with("v", "", None).assert_called_once_with(["--choose"])
        for answer, problem, opened in (("", "", True), ("n", "", False), ("i", "Git checkout", True)):
            with self.subTest(answer=answer, problem=problem):
                install = self.answer_with(answer, problem, url)
                install.assert_not_called()
                self.assertEqual(install.page.called, opened)


if __name__ == "__main__":
    unittest.main()
