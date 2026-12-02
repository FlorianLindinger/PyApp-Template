# PyApp-Template launcher changelog

Changes of this `DONT_CHANGE` folder. Versions follow Semantic Versioning as described in
README.md ("Versions"); `LAUNCHER_VERSION` in `pyapp_settings.py` names the current one.

## 0.0.1 - unreleased

The first versioned release; it contains every change below.

### 2026-12-02

- New compilation presets `release-gui` (`release` without a console) and `pyinstaller-gui`
  (a PyInstaller folder without a console).
- New `pyapp_api.reset_window_placement()`: forget the remembered window position, so the next
  start opens the window at its default place; the current run's position is not saved.
- A notification registers its app ID with Windows itself when Setup has not (a copied or moved
  folder, another PC), and records it so `remove-shortcuts` removes it; before, Windows dropped such
  toasts silently.
- README overview diagram names the browser shortcut's `B\B.bat` too; the project README's call
  chain moved here, its "What you can delete" to `code/pyapp/README.md`.
- New dev tool `update-launcher [--check] [--zip PATH] [--allow-major]`: downloads the newest
  release (or reads a `.zip`), shows the versions, changelog, new and removed settings and changed
  files, asks, then swaps `DONT_CHANGE` in a new window once the tool's window has closed
  (`scripts/standalone/launcher_swap.py`). Refuses major versions without `--allow-major`; the
  previous version stays in `generated/backups`. `check_for_update()` and the update check
  also return the release's `zip` address.
- `check_repository.bat` no longer reports pins hidden with `ignore_local_environment_pins.bat` as
  exceptions without effect.
- The interpreter test of `test_app_environment.py` also passes when the tests run from a venv's Python.
- Tests pass on Python 3.8 and 3.15: the layered-window alpha is read unsigned, and the
  access-violation tests no longer use `faulthandler._read_null()`, which 3.15 removed.
- `check_all.bat` is the maximal test: after the pre-push steps it runs the `slow` test group,
  `test_all_pythons` and `fresh_clone_test` (`--quick` skips them). The pre-push hook still runs only
  the fast steps. `release.bat` runs `check_all`, so releases also get the leak, changelog, repository,
  Ruff and Pyrefly checks (`--quick` is passed on).
- `pyapp_tools` batches are sorted into folders: `checks` (groups `check_all`, `check_quick`,
  `check_static`, `check_slow`, `check_compile`; `checks/single` for each check; `checks/tests` for the
  launcher test groups, formerly `tests/run_*_tests.cmd`), `inspect` (startup time, longest paths,
  splash preview) and `maintain` (release, import map, Git hooks, local pins). `check_all.py` takes the
  group as an argument (`--quick` still works).
- New checks in the full run: `test_browser_page` (the page tests with Node.js, which must be installed),
  the app's own tests, and `test_compilation_presets` (a Nuitka build and start of every preset).
- New `check_path_lengths` (in the full run): every path, also `.venv` and the files that appear
  later (bytecode, logs, run folders, `update-launcher`'s download and backup, every preset's build),
  fails when one is too long for Windows or the project folder path could grow by fewer than 40
  characters. `get_longest_paths.bat` uses it to list paths; `get_longest_paths.ps1` is gone.
- `update-launcher` unpacks only `DONT_CHANGE` (not the archive's folders above it) into
  `generated/update`, and keeps backups as `generated/backups/<version>-<yymmdd-hhmmss>`: short paths.
- PyInstaller as a second compiler: a preset (or settings.json) chooses `"backend": "pyinstaller"`.
  The structured settings map to PyInstaller's options, its build tool is installed temporarily like
  Nuitka, and new presets `pyinstaller` and `pyinstaller-onefile-gui` build in seconds without a C
  compiler. Linux builds stay Nuitka.
- The `release` compilation preset uses `--lto=auto` instead of `--lto=yes`: with the Zig compiler
  Nuitka downloads when Visual Studio is missing, forced LTO failed to link.

### 2026-12-01

- Add `ignore_local_environment_pins.bat [--off]` to hide untracked Python and uv pins locally in the
  template checkout. Other clones can still commit their own pins.

- Developer Tools can check the app with Ruff, Pyrefly or both. Each run can select Ruff rules
  and the Pyrefly preset. The checks use the app's folder exclusions and saved files.

- Set `app_check_exclude_folders` to skip repository-relative folders in Ruff and Pyrefly for
  both the local app hooks and the GitHub app-check workflow.

- Set `github_actions = ["checks"]` to generate a GitHub Actions workflow for Ruff lint, Ruff
  format and Pyrefly on app code. The `PyApp app checks` job can be required for merging into
  `main` and runs for its pull requests, pushes and merge queue.

- Opt in to Ruff lint, Ruff formatting and Pyrefly app checks with `pyapp.checkAppOnMain`.
  Set `pyapp.appCheckTiming` to `pre-commit` (default), `pre-push` or `both`. Pre-commit checks
  staged files on local `main`. Pre-push checks the commit sent to remote `main` from any branch.
  Disable Ruff with `pyapp.checkAppRuff` or select the Pyrefly preset (including `off`) with `pyapp.appPyreflyPreset`.

- New `pyapp_api.report_issue(kind, *, title, description, include_log, attach, extra)`: a prefilled problem report (`"bug"`), feature request (`"feature"`) or `"either"` on `issue_repository`, with system lines and the app's last printed lines cleaned of secrets and personal data (`scripts/standalone/leak_patterns.py`, now shared with the leak check); the full report goes to the clipboard or a file shown in Explorer. New setting `issue_log_lines` (default 300): the last printed lines kept in memory only, also with logs off, at most 1000 characters each. New form `.github/ISSUE_TEMPLATE/feedback.yml`; jump list entries `"report_problem"` and `"request_feature"` (default, left out without a repository). The clipboard code moved to `scripts/standalone/clipboard.py`.
- Replace `crash_report_issue_url` with `issue_repository`: `""` finds the GitHub repository in the project's git remote `origin` (an app that kept the template's remote does not report to the template), `"you/your-app"` names it, an `https://` address is any other issue form. GitHub issues open the new forms in `.github/ISSUE_TEMPLATE` (`bug.yml` with the report in its `log` field, `feature.yml`). Existing `crash_report_issue_url` values are no longer read.
- Taskbar grouping: every window of the app, also those of child processes, gets the starting shortcut's AppUserModelID and its relaunch command, icon and name, so it groups with the pinned shortcut and "Pin to taskbar" pins the shortcut instead of python.exe (`com_tools.set_window_strings`, also used for the console window now).
- New setting `taskbar_jump_list` (default settings, logs, crash logs, stop): Setup writes these shortcuts into the right-click menu of every start shortcut's taskbar button (`scripts/standalone/jump_list.py`).
- New setting `restart_after_crash` (default `0`): after a crash of the app, start it again the same way, up to that many times in a row per start by hand; the report shows for 3 s and the log notes the restart. Not after Ctrl+C, Stop, a missing package, a launcher error or a handled `after_interpreter_crash_script`.
- New setting `close_app_window_to_tray` (default `False`) and `pyapp_api.close_to_tray()`: the X of the app's own window hides it into the system tray (any framework, by replacing the window procedure in the app's process); the tray's Stop and the Stop shortcut still end the app.
- `taskbar_jump_list` gains `"start_modes"` (default, first): each start button's jump list offers the other enabled ways to start the app, never its own.
- New `pyapp_api.confirm_close(question)` (ask before the app's window closes with its X; `None` stops asking; Stop never asks) and `pyapp_api.close_behavior()` (the current question, close-to-tray state and `confirm_on_close`); close-to-tray and the question share one window hook.
- Notifications without Start Menu shortcuts: Setup registers the app's AppUserModelIDs with name and icon under `HKCU\Software\Classes\AppUserModelId` (recorded in `generated/registered_app_ids.json`, stale ones removed; `remove-shortcuts` removes them). Windows dropped toasts for unregistered IDs silently.
- Jump list entries `"separator"` (never first, last or doubled) and `"project_folder"` (Explorer); the default list is `start_modes`, a separator, settings, logs, crash logs, project folder, stop.
- New `pyapp_api.on_close(callback)` (the callback decides whether the X may close the window; it runs before `confirm_close`'s question) and `pyapp_api.instance_count()`.
- New setting `notify_when_hidden_in_tray` (default `True`) and `notify` parameter of `pyapp_api.minimize_to_tray()` / `close_to_tray()`: hide into the tray without the explaining notification.
- `pyapp_api.notify(..., via="tray")`: a notification from a temporary tray icon (`system_tray.show_balloon`), instant and without registration, gone with the icon; `via="toast"` (default) stays in the notification center. The docstring explains when to use which.
- `pyapp_api.on_stop` callbacks also run when Windows signs out or shuts down: a hidden window of the app's process answers `WM_ENDSESSION` (works with and without a GUI), the console handler takes the logoff/shutdown events, and Windows shows the app as saving while they run.
- New `pyapp_api.open_log()` (log folder with this run's log selected) and `open_crash_logs()` (crash log folder, created if missing), like the Logs and Crash-Logs shortcuts.
- New `pyapp_api.check_for_update(repository, current_version)`: the newest GitHub release if newer, else None (`update_check.fetch_latest` takes the repository now).
- The startup benchmark measures classic console, Windows Terminal, browser, and no-terminal launches against direct Python. The configured terminal shortcut remains selectable with `--targets terminal`.
- The launcher and watchdog defer traceback reporting and raw-output recovery imports until an error needs them, reducing warm startup overhead.
- Fewer standard-library imports on every start: `shutil` (and with it the bz2/lzma/zstd modules), `platform`, `tempfile`, `secrets`, `unicodedata` and `uuid` are imported only where they are used; random file and folder names come from `os.urandom`.
- Faster no-terminal starts (about 0.1 s here): `start_program.py` starts the hidden watchdog before its own imports, settings check and environment check, and releases it through the run folder's `launch.json` (go with the final environment changes, or cancel). The watchdog also ends when the launcher ends without deciding. Terminal and browser starts are unchanged, so no window appears for a start that then fails.
- Faster app start in every mode (about 25 ms with a terminal, 80 ms without here): the watchdog starts the venv's base `python.exe` itself with `__PYVENV_LAUNCHER__` instead of going through the venv's redirecting `python.exe` (`bg_watchdog.venv_interpreter`; only for a CPython venv of the launcher's own Python). The app sees the same `sys.executable`, `sys.prefix` and `sys.path`; the app's process is now the Python itself, without the redirector in between. `pyapp_api` no longer imports `subprocess` and `uuid` at startup.
- Faster browser terminal starts (about 0.5 s here): the page opens through the shell's default browser directly (`os.startfile`, webbrowser's first choice on Windows) instead of through `webbrowser`, whose import and search for browsers on PATH took about 0.3 s; `browser_host.py` binds the port and opens the page before it loads the package (`browser_terminal/opener.py`, `host.run(..., listener)`); and the watchdog starts while the page loads, waiting until the console has the page's size before it writes anything (new package setting `ready_env_var`, `PYAPP_BROWSER_CONSOLE_READY`).
- The launcher's start window (and the splash, after its minimum time) closes up to 50 ms sooner: the startup acknowledgement is checked every 10 ms instead of every 50 ms (watchdog: 20 ms).

### 2026-11-30

- Show the ASCII-art program name also at the start of an app with a terminal (classic console, Windows Terminal, browser), never twice in the same window. New setting `show_program_name_banner` (default `True`) turns it off everywhere.
- Rename settings: `print_prepend`, `input_prepend`, `log_print_prepend`, `log_input_prepend` -> `print_prefix`, `input_prefix`, `log_print_prefix`, `log_input_prefix`; `terminal_alpha` -> `terminal_opacity`; `start_in_shortcut_position` -> `use_shortcut_start_folder`; `start_on_windows_start` -> `start_with_windows`; `args_for_main_py`, `environment_for_main_py` -> `main_args`, `main_environment`; `foreground_after_success`, `foreground_after_failure`, `foreground_on_first_print` -> `bring_to_front_after_success`, `bring_to_front_after_failure`, `bring_to_front_on_first_print`; `flash_on_success`, `flash_on_failure` -> `taskbar_flash_on_success`, `taskbar_flash_on_failure`; `stop_running_shortcut_name` -> `stop_shortcut_name`; `error_date_format` -> `crash_report_date_format`; `tab_bar_color` -> `windows_terminal_tab_color`; `uv_user_python_visible_globally` -> `register_python_globally`. The old names are no longer read: rename them in existing `developer_settings.py` files, or their values are ignored and the defaults are used. `data/protected_baseline.json` regenerated for the unreleased 0.0.1.
- The app's own windows, for any GUI framework (`scripts/desktop/app_window_settings.py`): new settings `set_app_window_icon` and `set_app_window_title` (default `True`) replace a framework's default icon (Tk's feather, the Python icon, none) with `icon.ico` and a default title (`tk`, `python`, none) with `program_name`; an icon or title the app sets itself is kept. `remember_app_window_placement` (default `True`) reopens the first window where, and as large as, it was last closed (per PC, `generated/app_window_placement.json`; never off-screen). `app_window_title_bar` (default `"dark"`; `"light"`, `"windows"` follows Windows' app mode, `""` leaves it) sets the title bar color. Without a terminal, `start_minimized` / `start_maximized` act on the app's first window and `have_running_animation_in_taskbar` on each of its windows. The example `main.py` no longer sets its title and icon.
- Move rarely needed developer settings (native window controls, close confirmation, completion titles, taskbar indicators) into a new ADVANCED section at the end of `developer_settings.py` and `data/dev_settings_default.py`. Setting names and values are unchanged.
- Split `browser_terminal/host.py` into `pseudoconsole.py` (Windows API, ConPTY, window helpers), `web_server.py` (HTTP and WebSocket) and `terminal_session.py` (session, page messages, UI requests, opening files). `host.run`, `host.main`, `host.complete_config` and the `host.report_ignored` hook behave as before.
- Replace the duplicated Git command handling in `pyapp_tools/src` with `_git.output` (exit codes that count, empty result or explained error on failure, optional readable paths).
- Add the `slow` test group (`test_dev_tools_real_uv.py`, `run_slow_tests.cmd`): add, sync, upgrade, remove, clear-packages and change-python against the real uv and PyPI in a copy of the project. It runs only with `PYAPP_SLOW_TESTS=1`, which `run_slow_tests.cmd` sets.
- Replace the weekly workflow with a monthly one (`pyapp-template-monthly.yml`, the 1st of each month): the tests on Python 3.8 and the newest Python, and the fresh-clone check. The keepalive job is gone, so GitHub pauses the schedule after 60 days without repository activity.
- Test `make-self-contained` itself (declining, copying uv, rebuilding or syncing the environment, a Python outside the folder), not only its status. Hook and push-message tests check the key facts instead of whole sentences.

### 2026-11-24

- Shorten the browser host and Windows notification module paths. Keep the protected fallback path and stop predicting or generating its bytecode in the path scanner and fallback tests.

### 2026-11-16

- Rename the developer menu launcher to Open Developer Tools Menu.cmd and update documentation links and repository fixtures.

- Move Linux compilation launchers, settings and guide into dev_tools/compilation/linux; update backend lookup and relative launcher/documentation paths.

- Add WSL Linux compilation/setup developer commands, separate Linux settings, disposable Linux Python/app/Nuitka environments, Linux-native build storage, archived executable permissions and diagnostic reports. Keep Windows environments and launcher services separate.

- Automatically provide Nuitka and its helpers in a disposable build-package directory, constrained to installed app dependency versions. Preserve the managed environment and lock file, reuse already installed build packages, and remove temporary installations on success/failure/Ctrl+C. Keep dry runs and syntax-only checks installation-free.
- Organize developer launchers into packages, python, project and compilation subfolders; fix relative backend paths and update guides/callers. Remove duplicate root compilation launchers and the empty obsolete settings file/redirect guide. Preserve protected backend commands and legacy configuration reading for existing projects.
- Group compilation under a developer-tools submenu and dedicated editable folder. Add development, standalone, onefile and GUI presets; structured jobs, buffering, plugin/package/data inclusion settings; CLI overrides; separate preset output directories; and validation before environment preparation. Preserve existing commands and legacy extra arguments, and document compilation stages, recommended choices and launcher/runtime limits.

### 2026-11-15

- Stabilize the native tray regression by sending acknowledged conhost caption system commands and observing restored/maximized states before the next transition. Keep delayed tray callbacks and all minimize, placement, notification and cleanup assertions; launcher runtime behavior is unchanged.
- Add managed maximize-on-start and independent idle-sleep/display protection (off by default); release power requests at app completion and re-enable blocked conhost Close before reporting. Foreground/instance-focus restores tray-hidden windows. Add matching optional argument-friendly batch entry points, guarded one-attempt recovery with a final "crashed" argument, and additional native arithmetic/in-page crash statuses. Browser gains remembered live print/input prefix toggles, configurable toolbar visibility and a labeled activity/outcome indicator that survives reconnect and watchdog exit. Add managed-Python syntax validation and explicit Nuitka terminal/no-terminal standalone/onefile build and cleanup tools, with no automatic compiler installation. Extend supported-terminal/CI ANSI presentation and document runtime/host/compilation limits with regressions.
- Fix intermittent topmost regression failures by exercising a visible, off-screen, nonactivating tool window instead of a hidden window. Retain every native style assertion, remove the ineffective polling delay, and check topmost state on the real conhost probe too.
- Add explicit working_directory for managed/fallback starts, Ctrl+C interrupt/ignore/confirmation policies with Stop bypass, an optional noninteractive recovery script after recognized interpreter crashes, and a per-user Windows Startup shortcut applied/removed by Setup. Document scope, recovery logs/context, logging/buffering tradeoffs and measured import-only startup observations; cover paths, signal policies, crash gating and owned Startup shortcuts in regressions.
- Make validation less disruptive without skipping checks: hide captured-output worker/Git/WPF/verifier consoles and preserve diagnostics explicitly. Keep the native API probe hidden by default, with an opt-in visible mode for manual inspection. Retain the real tray window lifecycle checks because hiding/isolating their target changes Windows behavior. Wait briefly for the actual topmost flag under load while retaining its assertion.
- Add wrap_terminal_output=True with native conhost/WT console-mode control and a remembered live browser Wrap lines switch. Native no-wrap can overwrite the rightmost cell; browser no-wrap uses horizontal scrolling up to the existing 1,000-column host limit. Preserve other console flags and full log text; cover validation, native mode toggles, browser defaults, saved preferences and resizing.
- Use the app name and large app icon in minimize-to-tray notification titles; discard notices that cannot be displayed immediately instead of queueing stale instructions. Intercept balloon delivery in native regression probes while checking payloads/counts and retaining real tray/window lifecycle coverage, so validation no longer floods Windows notifications.
- Fix a race in the native conhost tray regression: acknowledge simulated Shell callbacks before starting the next minimize cycle instead of relying on a 50 ms sleep. Exercise delayed callbacks, retain all lifecycle assertions, and include window/controller state in timeout diagnostics.
- Move TODO, window lifecycle rules and the release checklist into docs; rename data/docs to data/readme_resources and update links. Keep documentation-only TODO edits exempt from the main-branch changelog gate.

- Run every Git-hook check against an isolated submitted checkout: commit checks use the index (including temporary path-only commit indexes); push checks use each distinct submitted commit's code, configuration and files. Preserve source refs for history checks, checkout line endings and local work/index; add real disposable Git regressions.
- Add docs/RELEASE_CHECKLIST.md and document window lifecycle transitions in docs/WINDOW_LIFECYCLE.md, linked from the launcher README. Cover placement/maximized restoration, duplicate restore, simulated Explorer recovery, quiet shutdown and completion close/recovery/foreground combinations. Finish taskbar activity for hidden terminals and use the owned dedicated WT window for foreground restoration.
- Make template-settings equality snapshot-aware: pre-commit compares staged developer/fallback files; pre-push regression checks compare both files at each pushed commit tip, including non-HEAD branches and multiple refs. Ordinary/manual test runs still compare working files. Preserve local preferences, compare values/comments, and fail closed on missing Git blobs or malformed refs; add disposable Git and real-hook regressions.
- Remove the system tray icon when its terminal is restored (including external foreground requests), and recreate it only on the next minimize. Explorer restart restores access without leaving an icon for a visible window; cover repeated cycles and native icon removal in regressions.
- Add replace_minimize_with_minimize_to_system_tray (off by default) for conhost/dedicated WT windows. Hide only after a recovery icon exists; request an explanatory Windows tray notification on every minimize, restore on icon/notification click, and offer per-run Stop with the existing timeout. Preserve access on notification/controller failures and Explorer restart; remove the icon during watchdog cleanup, including completion/recovery paths.
- Use terminal_alpha=None for host-default opacity. Reorder developer/fallback settings by launch, host/window, completion, taskbar, notifications, shortcuts/logs, appearance and installation; keep bootstrap literals unchanged. Evaluate completion titles and static notification text as f-strings in settings, preserve literal braces in consumers and replace only exit-time notification fields in one pass.
- Add optional native taskbar running activity, independent green/red success/failure highlights and attention flashing. Add configurable Windows completion notifications with plain-text title/body templates, disabled-delivery diagnostics and no optional Python dependencies. Move completion titles/WAV paths to developer settings, add classic-console allow_minimize/allow_maximize, and put backend behavior after version while keeping the empty-argument launch marker with launcher constants.
- Add terminal_alpha and always_on_top for native terminals, classic-console minimize/maximize caption controls, and confirm_on_close with explicit host capabilities: close everywhere, block for conhost, prompt/hide for browser tabs. Use a dedicated WT window for window-wide options; reject unsupported close modes before starting and preserve existing defaults.
- Always include the code folder on the application's import path for normal and fallback starts, retaining main-script-folder precedence so nested entry scripts can import shared root modules and code/settings.py.
- Print the actual unique crash-log filename immediately below the traceback after a successful write; make it clickable through Windows Terminal hyperlinks and browser-terminal file links, with plain paths elsewhere.
- Let Linux fallback users choose a Python executable or versioned command with python_command at the top of the shell file; default to system Python on PATH and remove automatic generated-environment probing. Keep explicit selections strict, paths quoted and dependencies user-managed.
- Make missing-file diagnostics actionable: name the path setting, offer correcting it or restoring the file, explain optional-file disablement and remind users to regenerate shortcuts after path changes.
- Send explicit browser-terminal titles and embedded status icons, including on automatic close, so completion appearance survives server shutdown. Add completion regressions, a settings-print button to the Tkinter example, settings-path/import guidance and rendered traceback images in the README.
- Leave generated shortcuts' Start in empty and rename the working-folder setting to start_in_shortcut_position: True keeps the Windows-supplied starting folder; False selects the main script's folder. Preserve explicit working-directory overrides and accept the legacy setting name for existing projects; document Setup regeneration and inherited-folder semantics.
- Protect the pyapp source tree from parent ignore patterns, re-exclude local caches/environments and allow only four portable generated files. Preserve nested temporary/release exclusions and test broad parent patterns, runtime artifacts and the excluded-ancestor limitation using real disposable Git repositories.
- Use a bold cyan fallback-start heading instead of a yellow background for better terminal readability.
- Add Start without launcher --LINUX.sh, preferring a working Linux .venv and falling back to Python 3.8+ on PATH. Reuse the standalone fallback helper with portable configured paths, Linux diagnostics and no Windows-icon injection or terminal pause; enforce LF for shell files and cover native Linux selection/argument/error behavior.
- Capture bounded, unredacted local/global variable representations in application traceback reports, including chains/groups and captured thread/shutdown errors. Add v to the close/recovery prompts to append the snapshot to the crash log (or export a separate system-temp text file) and open it; keep original tracebacks, automatic-close behavior and reports without frames intact.
- Add independent foreground_after_success=False and foreground_after_failure=True settings. Ctrl+C never requests completion foreground attention. Restore/focus classic-console or browser completion windows only when kept open, after other completion actions, preserving automatic-close behavior and reports if focus is denied.
- Make Git-hook headlines actionable from their first line: translate common test and repository failures into repairs, summarize multiple failures, name formatting/lint fixes and compatibility registrations, prioritize secret findings and explain commit-history repairs, and add clear context when a hook tool cannot run. Keep full diagnostics and file links below the headline.
- Fix CRLF endings in the new package-tool command files and register/document test_app_environment.py in the app test group and test-file table.
- Add foreground_on_first_print (off by default) for one-time classic-console/browser focus on the app's first stdout/stderr output, including imported modules. Keep hidden starts and pseudoconsole message windows hidden; attention failures cannot interrupt printing.
- Expose completion/button icon paths, rendered success/failure titles, resolved user settings/log/crash-log paths, project root and original start folder to the application through environment variables. Disabled paths are empty and path export creates no folders; launcher version is not exported.
- Register install-requirements and reset-imports as protected Developer Tools commands; report missing command registrations by name instead of dumping assertion lists into Git popups, and clarify the repair instructions.
- Install the highest matching stable uv release for uv_version ranges, checking all release-list pages and Windows archive/checksum availability instead of downloading latest and rejecting it. Keep exact-pin, unrestricted and matching-bootstrap download paths; preserve installed uv on lookup failure.
- Add Developer Tools commands to reset package declarations to reviewed imports (keeping retained constraints and requirements_path packages) and import a requirements file with uv add -r; provide standalone .cmd launchers and regression coverage.
- Capture errors from application `atexit` callbacks registered on Python 3.8/3.9, preserving native shutdown order, callback arguments, decorator returns and equality-based unregistration. Document the workaround's pre-setup registration limit.
- Clarify other Git-hook headlines: name failing launcher tests/checkers, explain compatibility and missing changelog failures, distinguish staged leaks from leaks in pushed commits, and give a Setup action when Python is missing.
- State explicitly in the blocked-push headline that developer settings do not match the fallback developer settings, using short filenames; keep full paths in the detailed diff.
- Add working folder, settings paths, crash-log folder, and the actual per-run log file to browser run info. Supply launcher metadata through a generic info-update API so the browser-terminal package remains reusable.
- Show the browser-terminal package folder in the browser run-info panel.
- Use `</>` for the browser code button and document symbols for logs and crash logs; add a crash-log folder button when its shortcut is enabled.
- Move notification options into their own section of the browser gear menu and remove the separate bell button.
- Add an OK button to dismiss the browser bookmark panel and return focus to the terminal.
- Clip browser-terminal selection highlights to each line's text and keep an arrow pointer over the terminal, with a hand for links.
- Browser terminal: zoom in steps of about 15 % (Ctrl+/-, Ctrl+wheel) and smoothly with a touchpad pinch, redrawn at most once per frame; files and folders opened from the page, and the page after clicking one of its notifications, come to the front.
- The raw output is written to the run folder in `tmp\runs` while the app runs; only after a failure with output is it moved next to the log as `.output.log`.
- Browser terminal: new `settings.py` with the defaults of every terminal (font, cursor, colors, zoom, scrolling, the gear menu's switches, notifications, bringing opened windows to the front).
- Enlarge the browser toolbar icons and buttons. Batch fractional touchpad scrolling once per frame, pause following while reading scrollback, and prevent pending output writes from overriding touchpad movements.

### 2026-??-?? - initial release

