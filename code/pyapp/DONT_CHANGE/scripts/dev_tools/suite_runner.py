"""Run one selected suite inside the application's Python, including temporary pytest."""

from __future__ import annotations

import importlib
import sys
import unittest
from pathlib import Path
from typing import TYPE_CHECKING, Iterable, List, Protocol, TypeVar

if TYPE_CHECKING:
    from typing_extensions import override
else:
    _Method = TypeVar("_Method")

    def override(method: _Method) -> _Method:
        return method


def selected(suite: str, name: str, markers: Iterable[str] = ()) -> bool:
    """Match a pytest item's markers or a unittest method's name. Manual always takes priority."""
    labels = set(markers)
    for label in ("manual", "slow", "smoke"):
        if name.startswith(f"test_{label}_"):
            labels.add(label)
    if "manual" in labels:
        return suite == "manual"
    if suite == "all":
        return True
    if "slow" in labels:
        return suite == "slow"
    return suite == "standard" or (suite == "smoke" and "smoke" in labels)


class _Mark(Protocol):
    name: str


class _Item(Protocol):
    name: str

    def iter_markers(self) -> Iterable[_Mark]: ...


class _Hooks(Protocol):
    def pytest_deselected(self, *, items: List[_Item]) -> None: ...


class _Config(Protocol):
    hook: _Hooks

    def addinivalue_line(self, name: str, line: str) -> None: ...


class _Session(Protocol):
    items: List[_Item]


class Preview:
    """Count the same named suites without running test bodies."""

    def __init__(self) -> None:
        self.counts = dict.fromkeys(("smoke", "standard", "slow", "all", "manual"), 0)
        self.total = 0

    def add(self, name: str, labels: Iterable[str] = ()) -> None:
        self.total += 1
        for suite in self.counts:
            if selected(suite, name, labels):
                self.counts[suite] += 1

    def discover(self, tests: unittest.TestSuite) -> None:
        if type(tests) is not unittest.TestSuite:
            raise TypeError(f"Cannot preview custom suite {type(tests).__name__}")
        for test in tests:
            if isinstance(test, unittest.TestSuite):
                self.discover(test)
            elif isinstance(test, unittest.TestCase):
                self.add(test._testMethodName)
            else:
                raise TypeError(f"Cannot preview {type(test).__name__}")

    def report(self) -> None:
        print(
            f"\nTests collected: {self.total}. Manual tests excluded from named automatic suites: {self.counts['manual']}."
        )
        for name, count in self.counts.items():
            print(f"  {name:<10} {count or '0 (empty)'}")


class SuitePlugin:
    """Use pytest's public collection hooks without importing pytest in the launcher."""

    def __init__(self, suite: str) -> None:
        self.suite = suite
        self.preview = Preview()

    def pytest_configure(self, config: _Config) -> None:
        for label in ("smoke", "slow", "manual"):
            config.addinivalue_line("markers", f"{label}: PyApp {label} tests")

    def pytest_collection_modifyitems(self, config: _Config, items: List[_Item]) -> None:
        if self.suite == "preview":
            return
        kept: List[_Item] = []
        removed: List[_Item] = []
        for item in items:
            labels = {mark.name for mark in item.iter_markers()}
            (kept if selected(self.suite, item.name, labels) else removed).append(item)
        items[:] = kept
        if removed:
            config.hook.pytest_deselected(items=removed)

    def pytest_collection_finish(self, session: _Session) -> None:
        if self.suite == "preview":
            for item in session.items:
                self.preview.add(item.name, {mark.name for mark in item.iter_markers()})


class SuiteLoader(unittest.TestLoader):
    """Filter unittest methods during discovery, before any fixtures run."""

    def __init__(self, suite: str) -> None:
        super().__init__()
        self.suite = suite

    @override
    def getTestCaseNames(self, testCaseClass: type) -> List[str]:
        names = super().getTestCaseNames(testCaseClass)
        return [name for name in names if selected(self.suite, name)]


def filter_discovery(tests: unittest.TestSuite, suite: str) -> unittest.TestSuite:
    """Check custom load_tests results as well as normally discovered methods."""
    if type(tests) is not unittest.TestSuite:
        raise TypeError(f"Cannot filter suite {suite} with custom suite {type(tests).__name__}")
    kept = unittest.TestSuite()
    for test in tests:
        if isinstance(test, unittest.TestSuite):
            kept.addTest(filter_discovery(test, suite))
        elif isinstance(test, unittest.TestCase):
            # Discovery failures must remain visible even in a filtered suite.
            if type(test).__module__ == "unittest.loader" or selected(suite, test._testMethodName):
                kept.addTest(test)
        else:
            raise TypeError(f"Cannot filter suite {suite} with {type(test).__name__}")
    return kept


def main(suite: str, framework: str, arguments: List[str]) -> int:
    # Match python -m pytest/unittest: the working folder is on the app's import path.
    sys.path[0] = str(Path.cwd())
    if framework == "pytest":
        pytest = importlib.import_module("pytest")
        plugin = SuitePlugin(suite)
        if suite == "preview":
            arguments = [*arguments, "--collect-only", "-qqq", "-p", "no:cacheprovider"]
        code = int(pytest.main(arguments, plugins=[plugin]))
        if suite == "preview" and code in (0, 5):
            plugin.preview.report()
        return code

    if suite == "preview":
        loader = unittest.TestLoader()
        tests = loader.discover(arguments[arguments.index("-s") + 1])
        if loader.errors:
            print(*loader.errors, sep="\n", file=sys.stderr)
            return 1
        preview = Preview()
        preview.discover(tests)
        preview.report()
        return 0 if preview.total else 5

    class Program(unittest.TestProgram):
        @override
        def runTests(self) -> None:
            self.test = filter_discovery(self.test, suite)
            super().runTests()

    program = Program(module=None, argv=["unittest", *arguments], testLoader=SuiteLoader(suite), exit=False)
    if not program.result.wasSuccessful():
        return 1
    return 0 if program.result.testsRun else 5


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1], sys.argv[2], sys.argv[3:]))
