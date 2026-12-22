"""Developer settings that a compiled app applies itself (scripts/compiled_extras.py)."""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import threading
import unittest
import uuid
from pathlib import Path
from types import TracebackType
from typing import Any, Dict, List, Optional
from unittest import mock

import project_location  # noqa: F401 - puts the launcher on the import path

# isort: split

from pyapp.DONT_CHANGE.scripts import app_api_support, compiled_extras, compiled_lifecycle


@unittest.skipUnless(os.name == "nt", "compiled Windows apps")
class CompiledExtrasTests(unittest.TestCase):
    def setUp(self):  # pyrefly: ignore[missing-override-decorator]
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def test_the_sign_in_entry_follows_the_program_and_spares_others(self):
        import winreg

        key = rf"Software\PyApp-Template-tests\{uuid.uuid4().hex}"
        self.addCleanup(winreg.DeleteKey, winreg.HKEY_CURRENT_USER, key)
        winreg.CreateKey(winreg.HKEY_CURRENT_USER, key).Close()

        def value() -> str:
            with contextlib.suppress(FileNotFoundError), winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as opened:
                return winreg.QueryValueEx(opened, "App")[0]
            return ""

        old, new = Path("C:/old/app.exe"), Path("C:/new/app.exe")
        with mock.patch.object(compiled_extras, "RUN_KEY", key), mock.patch.dict(os.environ):
            for test_start, program, enabled, expected in (
                ("1", old, True, ""),
                ("", old, True, f'"{old}"'),
                ("", new, False, f'"{old}"'),
                ("", new, True, f'"{new}"'),
                ("", new, False, ""),
            ):
                os.environ[compiled_extras.TEST_START] = test_start
                compiled_extras.start_with_windows(program, "App", enabled)
                self.assertEqual(value(), expected)

    def test_menu_icons_stay_and_change_their_folder_with_their_content(self):
        source, target = self.folder / "unpacked", self.folder / "icons"
        source.mkdir()
        (source / "app.ico").write_bytes(b"app")
        (source / "menu-stop.ico").write_bytes(b"one")
        first = compiled_extras.install_menu_icons(source, target)
        self.assertEqual([path.name for path in first.iterdir()], ["stop.ico"])
        self.assertEqual(compiled_extras.install_menu_icons(source, target), first)
        (source / "menu-stop.ico").write_bytes(b"two")
        second = compiled_extras.install_menu_icons(source, target)
        self.assertNotEqual(first, second)
        self.assertEqual(list(target.iterdir()), [second])

    def test_a_menu_request_reaches_every_running_copy_once(self):
        calls: List[str] = []
        done = [threading.Event(), threading.Event()]
        requests = [compiled_extras.MenuRequests(self.folder) for _ in done]
        requests[0].path("stop").write_text("from an earlier run", encoding="utf-8")
        with mock.patch.object(compiled_extras, "_POLL_SECONDS", 0.01):
            for copy, event in zip(requests, done):
                copy.watch({"stop": lambda event=event: (calls.append("stop"), event.set())})
            threading.Event().wait(0.1)
            self.assertEqual(calls, [])
            requests[0].path("stop").write_text("now", encoding="utf-8")
            self.assertTrue(all(event.wait(5) for event in done))
            threading.Event().wait(0.1)
        self.assertEqual(calls, ["stop", "stop"])

    def test_the_last_on_top_choice_counts(self):
        state = self.folder / "on_top.json"
        self.assertTrue(compiled_extras.remembered_on_top(state, True))
        for text, expected in (('{"windows": false}', False), ("[]", True), ("broken", True)):
            state.write_text(text, encoding="utf-8")
            self.assertIs(compiled_extras.remembered_on_top(state, True), expected)

    def end(self, **options: Any) -> compiled_extras.EndActions:
        values: Dict[str, Any] = {"success": [], "failure": [], "sounds": {}, "texts": {}, "logs": True, **options}
        with mock.patch.object(sys, "excepthook", sys.excepthook), mock.patch.object(
            sys, "exit", sys.exit
        ), mock.patch.object(compiled_extras.atexit, "register"):
            return compiled_extras.EndActions(
                "App", values, self.folder, str(self.folder / "stop-requested"), lambda: str(self.folder / "log.txt")
            )

    def test_end_actions_follow_the_outcome(self):
        (self.folder / "log.txt").touch()
        actions = {"success": ["open_log"], "failure": ["sound"], "sounds": {"failure": "sound-failure.wav"}}
        cases = (("end of the script", None, "open"), ("sys.exit()", 0, "open"), ("sys.exit(2)", 2, "sound"))
        for title, status, expected in cases:
            end = self.end(**actions)
            with self.subTest(title), mock.patch.object(compiled_extras.os, "startfile") as opened, mock.patch.object(
                end, "_play"
            ) as play:
                if status is not None:
                    self.assertRaises(SystemExit, end._watched_exit, status)
                end.finish()
                end.finish()
                self.assertEqual((opened.call_count, play.call_count), (1, 0) if expected == "open" else (0, 1))
        end = self.end(**actions)
        (self.folder / "stop-requested").touch()
        with mock.patch.object(compiled_extras.os, "startfile") as opened:
            end.finish()
        opened.assert_not_called()

    def test_an_interrupted_or_incomplete_program_is_not_restarted(self):
        run = self.folder / "run"
        run.mkdir()
        for error, restarts in ((KeyboardInterrupt(), False), (ModuleNotFoundError("x"), False), (ValueError(), True)):
            (run / "no-restart").unlink(missing_ok=True)
            end = self.end()
            end._previous_hook = mock.Mock()
            with self.subTest(error=error), mock.patch.object(
                compiled_lifecycle, "_supervised_run", run
            ), mock.patch.object(compiled_lifecycle, "_restarts_left", 1):
                end._hook(type(error), error, _raise_in_main_script(error))
                self.assertIs(compiled_lifecycle.will_restart(), restarts)

    def test_printed_output_is_recorded_without_the_launcher(self):
        stream = io.StringIO()
        output = mock.Mock(write=stream.write)
        with mock.patch.object(sys, "stdout", output), mock.patch.object(sys, "stderr", None):
            app_api_support.record_printed_output(2)
            self.addCleanup(app_api_support.record_output_lines, 0)
            for line in ("one", "two", "three"):
                print(line)
        self.assertEqual(stream.getvalue(), "one\ntwo\nthree\n")
        self.assertEqual(app_api_support.recent_output(), ["two", "three"])


def _raise_in_main_script(error: BaseException) -> Optional[TracebackType]:
    """The traceback that Python gives sys.excepthook."""
    try:
        exec(compile("raise error", "main.py", "exec"), {"__name__": "__main__", "error": error})  # noqa: S102
    except BaseException as raised:
        trace = raised.__traceback__
        return trace.tb_next if trace else None
    return None


if __name__ == "__main__":
    unittest.main()
