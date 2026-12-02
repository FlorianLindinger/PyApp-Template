# Launcher tests

Regression tests for the launcher in `code/pyapp/DONT_CHANGE` (not for your app). They need
any Python 3.8+ and only the standard library; nothing is downloaded, and everything they change
is a temporary copy, so they are safe to run at any time.

Run them after changing anything in `DONT_CHANGE`, or after updating the template:

- double-click `pyapp_tools/checks/tests/tests_all.bat` (uses the launcher's Python), or
- from a terminal in the `src` folder: `python run_regressions.py` (all, about 10 s one after another).

The test code is in `src`, the launchers in `pyapp_tools/checks/tests`. The tests are sorted into
groups (below), each with its own launcher: `tests_app.bat`, `tests_setup.bat`, `tests_browser.bat`,
`tests_git.bat`, `tests_tools.bat`, `tests_files.bat` and `tests_slow.bat`. From a terminal, name one or more groups or file
patterns: `python run_regressions.py browser`, `python run_regressions.py setup git` or
`python run_regressions.py test_wrapper.py`. `--list` shows the groups, `-q` prints one dot per
test, and `-j 0` runs the test files in parallel, one process each (about 5 s; the pre-push hook
uses it). `src/groups.py` defines the groups; a new test file must be added to one of them
(`test_files.py` checks this).

The `slow` group is the exception to "nothing is downloaded": it runs only with
`PYAPP_SLOW_TESTS=1` (`tests_slow.bat`, `check_slow.bat` and `check_all.bat` in `pyapp_tools/checks` set it) and is skipped otherwise; no GitHub workflow runs it. In PowerShell:
`$env:PYAPP_SLOW_TESTS = '1'; python run_regressions.py slow`.

`test_windows.py` runs on Windows only. Deleting this folder does not affect the launcher.

Validation keeps captured-output workers, Git/checker children and WPF helpers from opening
extra console windows. The taskbar/console API probe stays hidden while exercising its real
APIs. Captured checker output is forwarded explicitly, preserving diagnostics and exit codes.
No tests are skipped, assertions are retained, and parallelism is unchanged.

The caption/opacity/topmost probe uses an off-screen, nonactivating tool window with
`WS_VISIBLE`: a hidden window can accept a topmost request without acquiring `WS_EX_TOPMOST`.
It has no taskbar entry and retains immediate native style assertions. The real conhost API
probe also asserts its configured topmost state.

The tray lifecycle probe still briefly restores/maximizes its real conhost window. It uses
acknowledged caption-system commands to order console transitions, retaining every native
lifecycle assertion. Hiding or isolating that window changes Windows behavior and made the
native checks unreliable, so
its real desktop behavior is retained. Its notification balloons remain intercepted. To inspect
the normally hidden taskbar/API probe visibly, set `PYAPP_TEST_VISIBLE_WINDOWS=1` for the run
(PowerShell: `$env:PYAPP_TEST_VISIBLE_WINDOWS = '1'`; remove it afterwards with
`Remove-Item Env:PYAPP_TEST_VISIBLE_WINDOWS`). Actual appearance and other desktop rendering
remain manual checks in [the release checklist](../docs/RELEASE_CHECKLIST.md).

### `app`: starting and ending an app

| File | Covers |
| --- | --- |
| `test_entrypoint.py` | exit codes, prompts (`pause_on_success`), class-based expected problems, the `entrypoint.py <tool>` runner, app modules named like stdlib modules |
| `test_app_environment.py` | app environment variables, resolved icon/settings/log/project/start paths and completion titles, disabled paths, existing flags and no folder creation |
| `test_wrapper.py` | `script_wrapper.py` in a real interpreter: arguments, hidden launcher variables, no shadowing of the app's `protocol.py`, reports for exceptions, `SystemExit`, missing modules, `os._exit`, late worker-thread errors, log and print prefixes |
| `test_tracebacks.py` | exception chains, suppressed context, notes and groups (3.11+), success rules, the explicit exit-code mapping, rendering |
| `test_output_logs.py` | crash logs contain the app's prints; the raw output file is only kept after failures; the hidden completion handler never waits |
| `test_logs.py` | log paths, unique names, diagnostics log, `clean` (only the launcher's own logs, files in use, run folders), crash exit codes, unreadable process records |
| `test_shortcuts.py` | shortcut file names and order, outdated shortcut targets, taskbar identity per folder, removing shortcuts |
| `test_console_colors.py` | only hexadecimal color arguments can reach the color command; failure colors, native wrapping skips redirected output and reports denied modes; the `wt.exe` command line |
| `test_terminal_window.py` | close-policy capabilities, dedicated WT windows, native alpha/caption/topmost/Close styles and real conhost launch/wrap-mode toggles preserving other flags |
| `test_runtime_options.py` | power flags/release, maximize startup, hidden-window focus, crash codes/recovery arguments and recursion guard, generated batch ownership, live console prefixes, syntax/build tools and color opt-out |
| `test_system_tray.py` | app-name/icon notification payloads and repeat counts (balloon delivery intercepted), icon-before-hide recovery, Restore/Stop, owner safety, external/duplicate restore, simulated Explorer restart, native conhost geometry/maximized restoration and quiet cleanup |
| `test_completion.py` | hidden native-window completion/focus, close/recovery/foreground outcome combinations, taskbar activity/highlight/flash, notification safety/text/delivery and defaults |
| `test_banner.py` | the banner font renders the app name, supports German letters and Latin-1, skips missing characters; the console font it needs |
| `test_icons.py` | icons always use the bundled overlays; generated icons update silently, a question per icon for placed ones; small sizes in linear light; every `.ico` size |
| `test_dev_menu.py` | the dev tools menu offers every command exactly once; every prompt can be cancelled; missing-package recovery; `run-tests` finds the app's tests folders (never the launcher's) and runs them with pytest or unittest |
| `test_app_api.py` | `import pyapp_api`: the public names equal `PROTECTED_APP_API_NAMES`, every launcher feature does nothing without the launcher, `on_stop` callbacks (order, failures, once; after Ctrl+C in a real wrapper run, not after a normal end), forwarded starts reach a live listener and dead listeners are removed, `notify` and `restart` arguments |
| `test_update_check.py` | The launcher update check: off means no request, GitHub asked at most once a day (also when offline), only newer versions shown, "skip this version" and "don't check again" remembered in `tmp` |
| `test_hidden_caches.py` | Hiding cache folders (only the listed places, already hidden, missing folders, never raising) and the Git failure messages of the template tools (command, Git's text, hints, missing Git) |
| `test_fallback.py` | `scripts/actions/start_without_launcher.py` from a copy that has nothing else of the launcher: settings, arguments, environment, exit code, missing packages, unreadable settings; Linux shell LF, system/configured/versioned Python, relative paths, ignored generated environments and missing-Python/helper messages (shell execution on POSIX only) |
| `test_windows.py` | Windows only: registry records with job names, Stop ends the whole job (incl. grandchildren), graceful Stop via Ctrl+C, file lock |

Runtime-setting regressions also cover absolute/relative working folders and missing-directory
errors, real SIGINT plus ignored/confirmed/reentrant handling and Stop bypass, crash-cleanup
gating and real output capture, and per-mode Startup shortcut ownership/removal in temporary
folders. They do not register an actual Windows sign-in entry or display a Ctrl+C dialog.

### `setup`: settings, environment, uv and Python

| File | Covers |
| --- | --- |
| `test_settings.py` | validation of every setting, friendly errors for mistakes in `developer_settings.py`, `[bootstrap]` rules, the defaults file matching the template's `developer_settings.py`, editing settings (quotes, comments, CRLF, last definition) |
| `test_packages.py` | generated `pyproject.toml` round trip (markers, quotes, comments), copying `uv add` back, settings win on conflict, `requires-python`, `requirements_path`, nothing changes while the app runs, the launch fast-path fingerprint |
| `test_resolve_runtime.py` | `scripts/bootstrap/resolve_runtime.py`: settings, `uv_version` rules, messages for company PCs, the uv download folder, the runtime cache |
| `test_uv_fallback.py` | installing a Python retries once with a newer uv, and reports the error when none is available |
| `test_imports.py` | stdlib/local/launcher exclusions, nested `pyapp` folders, optional-import guards, unparsable files, installed metadata, the mapping file |
| `test_app_workflows.py` | `github_actions`: Setup creates, updates and removes only its own workflow files |
| `test_template_workflows.py` | Setup deletes the template's own workflows only in an app, only unchanged and alone; every template workflow job is skipped outside PyApp-Template |

### `browser`: the browser terminal

| File | Covers |
| --- | --- |
| `test_browser_terminal.py` | the launcher side: its shortcut, stable address and start link (never another program's), the console check that ignores an inherited variable; also runs the page's JavaScript tests (`browser_terminal/tests/test_web.cjs`) with Node.js when it is installed, as on GitHub's runners |
| `test_host.py` | in `browser_terminal/tests`, the package itself: a real pseudoconsole, input, Ctrl+C, UTF-8, start at the page's size, icon/color/notify requests, file links, only the page may connect, a copy of the folder runs on its own |

### `git`: the Git hooks and their checks

| File | Covers |
| --- | --- |
| `test_settings_snapshots.py` | real disposable Git index/commit comparisons, unstaged overrides, multiple push refs and staged-check CLI diagnostics |
| `test_git_snapshots.py` | isolated submitted code/configuration, checkout attributes, temporary index, source preservation, exact non-HEAD/multiple push tips and fail-closed exports |
| `test_git.py` | no ignore rule hides a launcher file |
| `test_git_hooks.py` | Real shell hooks in disposable repositories: failure diagnostics reach stderr and push refs reach the check |
| `test_git_leaks.py` | `pyapp_tools/check_git_leaks`: what counts as a leak; secrets are never printed in full |
| `test_staged_ruff.py` | `pyapp_tools/check_staged_ruff` (pre-commit hook): Ruff on the staged launcher files |
| `test_check_all.py` | `pyapp_tools/check_all` (pre-push hook): every check at once, with a summary, links to the lines in failed output; `check_changelog`: a push to main with launcher changes needs a `CHANGELOG.md` entry |
| `test_repository_check.py` | `pyapp_tools/check_repository`: problems that break clones, other PCs or Windows |

### `tools`: the maintainer tools in `pyapp_tools`

| File | Covers |
| --- | --- |
| `test_release.py` | `pyapp_tools/release`: version numbers, the changelog, the zip, the saved protected lists, `check_all` (`--quick` passed on) |
| `test_tools.py` | `pyapp_tools/fresh_clone_test`, `test_all_pythons` and `check_path_lengths`: the parts that can be checked without a clone |
| `test_verify_launcher.py` | diagnostic warnings, tool errors, successful checks and continuing after a failed check |
| `test_import_map.py` | `make_import_map`: approved HTTPS download sources, redirect restrictions, range headers and byte responses without network access, the cache |

### `files`: static checks of the shipped files

| File | Covers |
| --- | --- |
| `test_files.py` | CRLF batch and settings files, every referenced script exists, every tool has `main()`, the README file tables, links in every README (files and headings), every test file in a group with its launcher |
| `test_python38.py` | Python 3.8 compatibility of the launcher: lint targets, syntax and library calls, annotations that runtime type inspection can evaluate |
| `test_template_contract.py` | what must stay stable: the repository name in the Actions, what existing projects expect in `DONT_CHANGE` (the `PROTECTED_*` lists of `pyapp_settings.py` match the code, files outside use nothing else, nothing was taken off since the last release before a MAJOR version; the fallback start uses only the standard library) |

### `slow`: the dev tools with the real uv

| File | Covers |
| --- | --- |
| `test_dev_tools_real_uv.py` | in a copy of the project: `add`, `sync` after a hand edit, `upgrade`, `remove`, `clear-packages` and `change-python` with the real uv, PyPI and a second Python; `developer_settings.py`, `uv.lock` and the environment agree after each step |

Manual release check (not automated): Setup, start twice, Stop on the example window, the
open shortcuts, the `status`, `change-python` and `make-self-contained` dev tools, a moved and a copied folder.
