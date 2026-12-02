# PyApp-Template launcher (`DONT_CHANGE`)

This folder turns `code/main.py` into a Windows app: shortcuts with their own icon and taskbar
group, a Python and packages that set themselves up, logs, crash reports, a Stop shortcut and
developer tools. Application authors normally edit only `code/main.py`, `code/settings.py`
and `code/pyapp/developer_settings.py`; everything here is the machinery behind them and is
replaced as a whole when the template is updated.

This document explains how it works, file by file, for anyone who wants to understand, review
or change it.

For release validation, use [RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md).
The [window lifecycle rules](docs/WINDOW_LIFECYCLE.md) define tray, foreground and completion transitions.
See [runtime settings](docs/RUNTIME_SETTINGS.md) for working folders, Ctrl+C policies,
interpreter-crash cleanup, Windows sign-in startup and logging/performance notes.
See [runtime options and host support](docs/RUNTIME_OPTIONS.md) for maximize/power options,
bounded recovery arguments, batch entry points, browser controls and app/backend communication;
[app compilation](../compilation/README.md) covers Nuitka builds and syntax validation.

- [Overview](#overview)
- [Design rules](#design-rules)
- [What happens when you start the app](#what-happens-when-you-start-the-app)
- [The other shortcuts](#the-other-shortcuts)
- [The Python environment](#the-python-environment)
- [Process control and Stop](#process-control-and-stop)
- [Errors, tracebacks and completion](#errors-tracebacks-and-completion)
- [Console output](#console-output)
- [Every file](#every-file)
- [Versions](#versions)
- [Tests, linting and type checking](#tests-linting-and-type-checking)
- [Licensing](#licensing)

## Overview

```text
 shortcut (.lnk)
   └─ B\W.bat / B\N.bat / B\B.bat             tiny batch file, the shortcut's target: console, no console, browser
        └─ scripts\bootstrap\run.bat
             ├─ scripts\bootstrap\ensure_runtime.bat   finds uv and a Python (cached in tmp\runtime.cmd)
             │    └─ scripts\bootstrap\resolve_runtime.py   only when the cache is stale: installs uv/Python
             └─ python -I -S scripts\entrypoint.py scripts\actions\start_program.py
                  ├─ scripts\env\venv.py: ensure_environment()   pyapp\generated\.venv matches uv.lock
                  └─ scripts\runtime\bg_watchdog.py   (new console, or hidden)
                       ├─ scripts\runtime\script_wrapper.py  ──runs──▶ code\main.py   (app's .venv Python)
                       └─ scripts\runtime\process_exit.py    success / failure / crash / Ctrl+C handling
```

Three Pythons can be involved, but usually they are the same installation:

| Name | What it is | Runs |
| --- | --- | --- |
| launcher Python | The project's Python, started with `-I -S`: isolated, no `site`, standard library only | everything in this folder except the wrapper |
| app Python | `code/pyapp/generated/.venv/Scripts/python.exe` | `script_wrapper.py` and `main.py` |
| uv's Python downloads | Python builds uv installs (per user, or inside the project with `python_source = "local"`) | the base of both of the above |

## Design rules

- **Standard library only, Python 3.8+.** Every `.py` file here runs on any Python uv can
  install, without packages: the app's packages can never break the launcher. Use
  `from __future__ import annotations` with `typing.List`, `Optional`, and `Union`
  so `typing.get_type_hints()` also works on 3.8 (Ruff preserves runtime typing).
  Use public protocols for structural types; no `match`, no parenthesized `with`, no
  `str.removeprefix`, no `functools.cache` (`tests/src/test_python38.py` checks this).
- **Name modules for their responsibility.** For example, `dev_tools/python_versions.py`
  handles developer commands, while `env/pythons.py` finds interpreters. Use snake_case
  for Python files and functions, PascalCase for types, and a leading underscore for
  private helpers. Give entry-point modules a short docstring describing their role in
  the launch sequence.
- **Settings are read when needed, never at import time** (`config.settings()`), so a mistake
  in `developer_settings.py` becomes a short message with a line number instead of a traceback.
- **Every tool is a plain module with a `main()`**, run by `scripts/entrypoint.py`, which owns
  the error, exit-code and "Press Enter" policy (see [Errors](#errors-tracebacks-and-completion)).
- **Cosmetic steps never stop the app.** Window icon, title, colors, focus and taskbar identity
  may fail on some systems; those errors are recorded in `tmp/diagnostics.log`
  (`scripts/diagnostics.py`) instead of being shown or silently lost.
- **Nothing outside the project folder is changed** except what the settings ask for: uv's own
  per-user folders, the Start Menu/Desktop shortcuts and the per-user uv/Python install.
- **Paths are defined once** in `pyapp_settings.py`. The batch and PowerShell files cannot
  import it and repeat a few folder names; change them together (and `code/pyapp/.gitignore`).

## What happens when you start the app

1. **Shortcut.** Setup creates `PyApp-Template.lnk` with target
   `conhost.exe "...\DONT_CHANGE\B\W.bat" <app id>` (classic console) and the AppUserModelID
   of this project copy. The `(no Terminal)` shortcut targets `B\N.bat`. Both start minimized.
2. **`B\W.bat` / `B\N.bat`** set `PYAPP_LAUNCH_MODE` (`terminal` / `no_terminal`) and
   `PYAPP_ENTRY_SCRIPT=scripts\actions\start_program.py`, then call `scripts\bootstrap\run.bat`.
3. **`scripts\bootstrap\run.bat`** calls `ensure_runtime.bat` and then runs
   `"%PYAPP_PYTHON%" -I -S -X utf8 scripts\entrypoint.py "%PYAPP_ENTRY_SCRIPT%" %*`.
4. **`scripts\bootstrap\ensure_runtime.bat`** creates `tmp\` if needed and loads `tmp\runtime.cmd`
   (the paths of uv and the launcher Python) when its stamp still matches: this folder's path
   (a copied project never uses the original's uv/Python), the time and size of
   `developer_settings.py` and the time/size of `pyapp\generated\.python-version`, and both executables
   exist. Otherwise it runs `resolve_runtime.py`. The cache is UTF-8 and read with code page
   65001 unless its first line is `rem ascii`, so non-ASCII project paths work.
5. **`scripts\bootstrap\resolve_runtime.py`** (only when the cache is stale) reads the `[bootstrap]`
   settings from `developer_settings.py` with a line parser (one-line literals; the last
   definition wins, like Python), finds or installs uv (`uv_prefer`, `uv_install_if_missing`,
   `uv_version`; a local uv is downloaded from GitHub and checked against its SHA-256), finds
   or installs the project's Python with uv (`pyapp\generated\.python-version`, else `python_version`),
   checks the 3.8 minimum and writes the cache. It holds `tmp\bootstrap.lock` so two starts
   do not install at the same time.
6. **`scripts\entrypoint.py`** puts the `code` folder on `sys.path` and runs
   `scripts\actions\start_program.py`'s `main()`.
7. **`scripts\actions\start_program.py`** validates the settings, resolves the launch mode (`conhost`,
   `wt`, `browser` or `no_terminal`; Windows Terminal falls back to the classic console when missing),
   gives its own minimized window the app's title, icon and taskbar group, applies
   `instance_policy` (allow / focus the running one / ask / replace / block, see
   `scripts\instance_policy.py`), deletes old run folders when no instance is running and
   calls `ensure_environment()` (see [The Python environment](#the-python-environment)).
   It then reserves a run folder `tmp\runs\<id>\` and starts the watchdog in a new console
   (`conhost.exe` or `wt.exe`), in the browser terminal (below) or hidden, and waits until the watchdog writes
   `startup.json` ("started", "cancelled" or an error). Then this window closes.
   A `no_terminal` start is the exception: before its own imports and checks, `start_program.py`
   reserves the run folder and starts the hidden watchdog, which loads while the launcher works and
   then waits for `launch.json` (go, with the final environment changes, or cancel; it also ends
   when the launcher ends without deciding). A visible terminal is never started before the checks.
   From the browser terminal shortcut (`B\B.bat`, mode `browser`), **`scripts\runtime\browser_host.py`**
   runs hidden: it starts the self-contained **`browser_terminal`** package (see its README; it can
   be copied into other projects) with the launcher's diagnostics log. The
   package starts the watchdog in a Windows pseudoconsole (ConPTY), serves its page (xterm.js,
   bundled) on `127.0.0.1` with a random port and token, streams the console over a WebSocket and
   opens the page in a new tab of the default browser. To start sooner, `browser_host.py` binds the
   port and opens the page before it loads the package (the browser's request waits for the server),
   and the watchdog starts while the page loads; it waits until the console has the page's size
   (`PYAPP_BROWSER_CONSOLE_READY`) before it writes anything. It finds the browser window by the page's
   unique first title, brings it to the front, and stores its handle in the run folder (`browser-window.json`, used by `instance_policy = "focus"`).
   Its address is stable per project copy (`scripts\browser_links.py`): `http://<name>.localhost:<port>/<key>/`
   with a port derived from the taskbar identity and a per-PC key in `generated\browser_terminal_key.txt`
   (not committed), or `browser_terminal_address`. Setup shows it and registers the start link
   `<name>://start` for the current user (HKCU), which starts the browser terminal shortcut's launcher.
   Window icon and `color` changes cannot pass through a pseudoconsole: `console_tools` appends
   them to `browser-ui.jsonl` instead. Closing the page ends the program after a 5-second grace
   period (a reload reconnects), like closing a console window.
8. **`scripts\runtime\bg_watchdog.py`** puts itself into a Windows job object (so Stop can end
   every process the app starts, see [Process control](#process-control-and-stop)), registers
   the run in `tmp\running\` under the instance policy, sets the console's title, icon, colors
   and taskbar identity, opens the log file, and starts the app Python with
   `script_wrapper.py --config tmp\runs\<id>\wrapper.json`. When the `.venv` is a CPython venv of
   the launcher's own Python, it starts that base `python.exe` directly with `__PYVENV_LAUNCHER__`
   set, as the venv's `python.exe` would (one process start less; `sys.executable`, `sys.prefix` and
   `sys.path` are the same). It shows the app's output in the
   console; the wrapper writes the log. Output that bypasses Python's streams (native code, child
   processes) goes to `output.log` in the run folder (`tmp\runs\<id>`) first, which the wrapper merges into
   the log as it arrives; after a failure with output the watchdog moves it next to the log as
   `<log>.output.log`, otherwise it is deleted. It waits for the app to end,
   unregisters, and calls `process_exit.py` with the outcome. In no-terminal mode a completion
   window only appears when something needs to be shown.
9. **`scripts\runtime\script_wrapper.py`** runs inside the app Python. It removes the launcher's
   variables from the environment, sets `sys.argv` (`main_args`) and `sys.path[0]` exactly
   like `python main.py`, adds the `code` folder immediately after the main script's folder
   when they differ, sets up the log and the print/input prefixes, writes `ready`, and runs
   `main.py` with `runpy`. It records the outcome in `result.json` and, for exceptions
   (including `SystemExit` with an error code and errors in worker threads or Tkinter callbacks),
   a traceback report in `traceback.json` (format in `scripts\runtime\_pyapp.py`).
10. **`scripts\runtime\process_exit.py`** reads the report and applies the settings for the outcome:
    title, window colors, icon, sound, crash log, opening the log or `main.py`, keeping the
    window open. For a missing package it offers to install it and restart.

The app gets these environment variables: `PROGRAM_NAME`, `ICON_PATH`, `APP_ID` (its taskbar
identity), `PROGRAM_HAS_TERMINAL` (`1`/`0`), `LOG_PATH`, `WDIR_IS_SCRIPT_DIR`,
`CLOSE_AFTER_SUCCESS` and `CLOSE_AFTER_FAILURE`.

The normal launcher also supplies these variables to the app and its imported modules:

| Variable | Value |
| --- | --- |
| `SUCCESS_ICON_PATH`, `FAILURE_ICON_PATH` | Completion icons for a GUI. |
| `SETTINGS_ICON_PATH`, `LOG_ICON_PATH`, `CRASH_LOG_ICON_PATH`, `OPEN_CODE_ICON_PATH` | Icons for matching GUI buttons. |
| `TITLE_AFTER_SUCCESS`, `TITLE_AFTER_FAILURE` | Completion titles with the program name already filled in. |
| `USER_SETTINGS_PATH` | Absolute user settings file path, resolved relative to `developer_settings.py`; empty when disabled. |
| `LOG_DIR` | Folder of this run's actual `LOG_PATH`; empty when logging is disabled for this launch. |
| `CRASH_LOG_DIR` | Configured crash-log folder, with date placeholders and relative-path rules resolved; empty when crash logging or its path is disabled. |
| `PROJECT_DIR` | Project root containing `code/`, independent of the app's working folder. This is not uv's internal project folder in `pyapp/generated/`. |
| `START_DIR` | Original launch folder, even when the app runs from its script's folder. |

These are strings in `os.environ`, not Python global variables. For example,
`root.title(os.environ["TITLE_AFTER_SUCCESS"])` reuses the completion title, and
`Path(os.environ["USER_SETTINGS_PATH"])` gives the settings path (check that it is nonempty first).
Exporting paths creates no files or folders: settings/icons may be absent, and the crash-log
folder is normally created only when a report is written. Check existence before opening them.
Direct Python starts and Start without launcher do not supply this full set; use
`os.environ.get("USER_SETTINGS_PATH", "")` if the app must also work that way.

Set `bring_to_front_on_first_print = True` in developer settings to restore and request focus for
the classic console or browser terminal on the app's first nonempty stdout/stderr write.
It defaults to `False`, works with prints from imported modules, and attempts attention only
once across both streams. It does not show a window for hidden launches. Native Windows Terminal
focus is not supported by this option: its pseudoconsole window is deliberately left hidden.
Windows/browser focus policies may refuse activation. Merely starting or logging silently
does not trigger it; startup output from the launcher does not count as app output.

Completion has `bring_to_front_after_success = False` and `bring_to_front_after_failure = True`
by default. Ctrl+C does not count as failure for foreground attention and never requests it
on completion. These settings restore/request
focus for the classic console or browser terminal after the report, log-opening and sound
actions, when the window stays open. They do not override `close_after_*`: for example, use
`close_after_success = False` with `bring_to_front_after_success = True` to show the finished window.
Recovery that keeps the window open can also request focus. Windows/browser policies may deny
focus, and native Windows Terminal focus remains unsupported.

## Exporting traceback variables

At an application traceback's close prompt, type `v` to save its local/global variable snapshot
and open it as text; Enter still closes the window. The missing-package recovery menu accepts
`v` too. It works through the classic console and the browser terminal's normal input.
If a crash log was written, the snapshot is appended there once; otherwise an explicit export
creates a separate `pyapp-variables-*.txt` file in the system temporary folder. Repeating `v`
opens the saved file again. Automatically closing windows do not acquire an extra prompt.

Values are captured in the temporary traceback JSON while the Python frames are still available;
ordinary terminal output and crash logs do not include the variable section unless requested.
The snapshot lists locals/globals per traceback frame, including visible exception chains,
exception-group children, and captured worker-thread/shutdown errors. Values are **not redacted**.
Python representations are bounded (40 container items, 4096 string/custom-representation
characters, limited nesting), so large arrays/containers may be summarized; this is a readable
diagnostic snapshot, not a restorable memory dump. Custom `__repr__` code runs while capturing
and may be expensive; representation errors do not replace the original exception.
Native crashes without a Python traceback, compilation failures without live app frames, and
threads absent from the traceback cannot provide their variables.

## The other shortcuts

Setup leaves each generated shortcut's **Start in** property empty, so it does not retain an
old folder after the link is moved. With `use_shortcut_start_folder = True`, the app keeps
the starting folder Windows supplies. This uses the shortcut's position when Windows starts
it there; the launcher does not determine the `.lnk` file's physical location. With `False`,
the app switches to the main script's folder. Direct batch starts keep the caller's starting
folder when enabled. Import paths are independent of this setting.
Run Setup to clear **Start in** on existing generated shortcuts. Explicit `wdir` overrides
passed to the shortcut generator are still honored.

| Shortcut | Target | What it does |
| --- | --- | --- |
| `Stop <name>` | `B\Q.bat` → `scripts\actions\stop_program.py` | Stops every running instance of this project copy (see below) and closes after a short countdown. |
| `<name> - Settings` | `B\S.bat` → `scripts\actions\open_file.py` | Opens the user settings file (`user_settings_path`). |
| `<name> - Edit Code` | `B\M.bat` → `scripts\actions\open_file.py` | Opens the file set in `main_script_path`. |
| `<name> - Logs` / `- Crash Logs` | `B\L.bat` / `B\C.bat` → `scripts\actions\open_folder.py` | Opens the log / crash-log folder. |
| `<name> (Browser)` | `B\B.bat` → `scripts\actions\start_program.py`, mode `browser` | The app with its console in a browser tab (see `browser_terminal`). |

The "open" shortcuts carry no path: on every click their `B\*.bat` runs
`scripts\actions\open_file.py` / `open_folder.py`, which read the current settings
(`main_script_path`, `user_settings_path`, `log_path`, `crash_log_path`) and open the file in VS Code
(else Notepad) or the folder in Explorer. So they follow a changed setting without Setup, and their
command line stays short. Resolving costs about 0.2 s per click compared with a stored path.

`Setup - run first and after moving folder.cmd` (project root) runs `scripts\actions\setup.py`: banner,
environment, then every enabled shortcut (project folder, Start Menu, Desktop), and removes the
shortcuts it created earlier that are no longer wanted. `code\pyapp\Open Developer Tools Menu.cmd`
and `code\pyapp\compilation\Compilation Tools.cmd` run `scripts\dev_tools\main.py <command>`
([developer tools](../README.md#developer-tools)),
and `code\pyapp\icons\*.cmd` run `scripts\actions\gen_icons.py`.

## The Python environment

`code/pyapp/generated` is the uv project directory. `developer_settings.py` is the only file people edit:

- `python_version` is the requested Python; `pyapp/generated/.python-version` records the one the
  project actually uses (written on the first start). A different `python_version` opens a
  migration menu (re-lock keeping versions, upgrade all, empty package list, keep, write back).
  `""` and loose requests (`"3"`, `">=3.12"`, a range `"3.12-3.14"`) record the resolved `X.Y`
  (`X.Y.Z` when the request allows only some patches of it) and count as unchanged while that
  version is inside them, so a newer Python release never leaves `uv.lock` unused
  (`scripts/standalone/python_request.py`; uv has no range syntax, so ranges become `>=3.12,<3.15`).
- `packages` is the dependency list. `pyapp/generated/pyproject.toml` is **generated** from it
  (`scripts/env/pyproject.py`) with `requires-python = "==X.Y.*"` and `required-environments` for
  64-bit Windows, so uv never locks a release without a Windows build (PyQt5's `pyqt5-qt5` 5.15.19). Its header records the list
  it was generated from, so a change made in the file itself (e.g. `uv add` in the package
  terminal) is copied back into `packages` instead of being overwritten.
- `pyapp/generated/uv.lock` pins every package with hashes; commit it together with the settings.
- `pyapp/generated/.venv` is the app's environment.

`ensure_environment()` (`scripts/env/venv.py`) runs on every start and by Setup and the dev tools:

1. **Fast path:** when `tmp/environment.ok` matches a fingerprint of everything below
   (project folder, interpreter, uv, `pyproject.toml`, `uv.lock`, `.python-version`, the venv's
   `pyvenv.cfg`, `python.exe` and `site-packages`), it returns immediately.
2. Otherwise, under `tmp/environment.lock`: regenerate `pyproject.toml`, `uv lock` when it
   changed (offline first), re-link `.venv` to the project's Python when the project moved
   (`uv venv --allow-existing`, keeps the packages, works offline) or rebuild it beside the old
   one when the Python minor version changed, then `uv sync --locked --inexact` (offline first),
   and write the new stamp.

Downloads happen only when needed. If the chosen uv cannot install the requested Python and does
not list it among its downloads (`uv python list <request> --only-downloads`), the newest uv is
fetched to `%LOCALAPPDATA%\PyApp-Template\uv` (never on PATH), the install is retried, and that uv is
used from then on while it is newer. When the uv lists it, the download itself failed (offline,
proxy) and no other uv is fetched; when its answer is unclear, the newer uv is fetched anyway.
When uv must be downloaded, an exact `uv_version` pin downloads that release directly and
`""` downloads latest. A range such as `">=0.9,<0.10"` selects the highest matching stable
release with a Windows archive and SHA-256 checksum for this PC's architecture. Range lookup
uses the paginated [GitHub releases API](https://docs.github.com/en/rest/releases/releases#list-releases)
at `api.github.com`; downloads use `github.com`. Both must be reachable through the proxy/firewall.
An already available bootstrap uv that satisfies the range can be reused. If no release matches,
installation stops with a clear error and leaves the installed uv unchanged.

`scripts/env/uv.py: uv_environment()` builds uv's environment variables and mirrors
`set_uv_environment` in `resolve_runtime.py`; keep both in sync (a test compares the variables
both remove). The user's other `UV_*` variables are kept, `UV_CACHE_DIR` too unless
`uv_cache = "local"`; those that would change what uv does with the project (`UV_OFFLINE`,
`UV_FROZEN`, `UV_LOCKED`, `UV_NO_SYNC`, `UV_PYTHON_DOWNLOADS`, ...) are removed. Python
lookups run from the system temp folder, because uv would otherwise treat `pyapp/generated/.venv` as
"the" Python; project commands use `code/pyapp/generated`.

Self-contained folders (`make_self_contained` dev tool): uv in
`pyapp/generated/uv`, Python in `pyapp/generated/pythons`, the uv cache optionally in
`pyapp/generated/uv-cache` (not needed: packages are copied into `.venv`, not linked to the cache). The `.venv` is relocatable and re-linked after a
move, so a copied folder works offline on another PC.

## Process control and Stop

- **Registry.** `tmp/running/` holds one record per running watchdog
  (`scripts/runtime_state.py: ProcessRegistry`): PID, process creation time and executable (so a
  reused PID is never mistaken for the app), console window, app process, run folder and job
  name. A project-specific named Windows mutex serializes changes; it is never held while waiting.
- **Job objects.** The watchdog creates a Windows job and puts itself in it before starting the
  app, so every process the app starts (also grandchildren) belongs to the job.
- **Stop** (`scripts/actions/stop_program.py`, and `instance_policy = "replace"`) first asks each
  instance to close: `WM_CLOSE` to the app's windows, or Ctrl+C to its console
  (`scripts/runtime/send_ctrl_c.py`, a small detached helper, because a process can only send Ctrl+C to
  a console it is attached to). It writes `stop-requested` into the run folder, so the watchdog
  ends without sounds, menus or prompts. After `stop_timeout_seconds` the job is terminated
  (fallback: the process tree, via Toolhelp and `TerminateProcess`; no `taskkill`/WMI).
- **Taskbar identity.** Each project copy has its own AppUserModelID: program name plus a hash of
  program name and project folder (`scripts/desktop/shortcuts.py: project_app_id`). Setup stores it in
  the shortcuts (`scripts/standalone/com_tools.py`); the launcher sets it on its consoles and the app's
  process. The no-terminal shortcut uses the same ID plus `W`, and so does the completion window
  of a no-terminal launch, so each window groups with the shortcut that started it.
- `scripts/desktop/windows_focus.py` brings a running instance to the front (`instance_policy = "focus"`).

## Errors, tracebacks and completion

- **Expected problems** (`scripts/errors.py`): `SettingsError` (wrong setting),
  `SetupError` (uv/Python/download problems) and `LaunchCancelled`. `entrypoint.py` shows them
  as one red ERROR line without a traceback; mistakes inside `developer_settings.py` itself
  (syntax error, `Ture`, ...) are reported with their line number.
- **Unexpected errors** in a tool: the tool's `fail_message`, then the traceback.
- **Ignored errors** (cosmetic steps): `diagnostics.note_ignored()` appends them to
  `tmp/diagnostics.log` (the `status` dev tool shows the count; `PYAPP_DEBUG=1` prints them).
- **Shutdown callbacks (`atexit`).** A failing application callback is reported as a failure even
  when Python exits with code 0. Python 3.10+ uses `sys.unraisablehook`; on Python 3.8/3.9 the
  wrapper intercepts registrations made after its setup while keeping Python's native shutdown
  order and `unregister()` behavior. Callbacks registered before that setup, or through a saved
  reference to the original registration function, are outside the older-version workaround.
- **Exit codes** between the wrapper and the watchdog (`WrapperExit`) and between the watchdog
  and `process_exit.py` (`ExitMode`) are defined in `scripts/runtime/_pyapp.py`, with deliberately
  different numbers and an explicit mapping (`EXIT_MODE_FOR_WRAPPER_EXIT`).
- **Traceback reports.** The wrapper removes its own and `runpy`'s frames, so a report looks
  like `python main.py`. It stores CPython's formatting (used for exception groups) and a
  structured chain (cause/context, notes) with `traceback_lines_before` / `_after` source lines
  for the app's own files. These counts are configured in `pyapp_settings.py`.
  `scripts/traceback_render.py` renders it: full paths as
  `path:line in function`, a `>` at the failing line, then the error and the script, time and
  Python details; in color on black so it stays readable on any window color, plain in crash
  logs.
- **Outcomes** (`process_exit.py`): `success`, `failure` (an exception, a non-zero exit, an
  interpreter crash such as an access violation, no report written, or a launcher error) and
  `keyboard_interrupt`. Each has `close_after_*` and `open_log_file_after_*`; success and failure
  have `play_sound_after_*`, and failure has `open_crash_log_after_failure`. Window titles are
  `title_after_*` f-strings evaluated directly in `developer_settings.py`; no later title formatting.
  `sound_after_success` / `sound_after_failure`
  select the WAV files (empty disables playback). Failures turn the window black. Every non-success
  writes a crash log unless `enable_crash_log = False`.
- **Missing packages**: a `ModuleNotFoundError` for an import that is not one of the app's own
  modules offers to add the package (`uv add`), install it without recording it, find all
  imports (`scripts/import_finder.py`), open the package terminal, or quit; then it restarts.

## Console output

All launcher windows share one look (`scripts/console_tools.py`): `print_heading` (cyan
"── Title ──"), `print_step` ("» doing something"), `print_info` (grey notes),
`print_success` / `print_warn` / `print_error` (OK, !, ERROR badges), `ask`,
`wait_for_enter`, `print_choices` (numbered menus) and `print_fields` (aligned values). Colors
appear only on a real console, never in redirected output or log files. Windows that stay open
for a while (Setup, dev tools, installing Python or packages) start with the program name in
ASCII art (`scripts/banner.py`). The batch/Python bootstrap and the
`.cmd` files use the same badges.

## Every file

### Root of `DONT_CHANGE`

| File | Purpose |
| --- | --- |
| `README.md` | This document. |
| `CHANGELOG.md` | Changes per version; the newest heading matches `LAUNCHER_VERSION`. |
| `docs/RELEASE_CHECKLIST.md` | Repeatable candidate, automated, desktop and artifact validation with recorded evidence. |
| `docs/WINDOW_LIFECYCLE.md` | Host capabilities and explicit window/tray/completion state transitions and coverage. |
| `docs/RUNTIME_SETTINGS.md` | Working folder, Ctrl+C policy, crash cleanup, Windows Startup, logging and startup review. |
| `docs/TODO.md` | Open items and ideas. |
| `LICENSE.md` | License of this folder (MIT), which also covers the bundled banner font. |
| `app_api.py` | What main.py gets with `import pyapp_api`: notifications, `on_stop`, taskbar progress and badge, dialogs, `keep_awake`, `report_error`, `restart`, forwarded starts. Standard library only, Python 3.8+, no-ops without the launcher; the names are `PROTECTED_APP_API_NAMES`. The wrapper registers it as `pyapp_api`. |
| `pyapp_settings.py` | Every internal path and constant (`LAUNCHER_VERSION`, folders, icon paths, file names, defaults). Imported by almost everything; changes nothing on import. |
| `ruff.toml`, `pyrefly.toml` | Lint and type-check settings for this folder only (Python 3.8, Windows, 120 columns). |
| `.gitignore` | Keeps `tmp/`, caches and `__pycache__` out of Git. |
| `tmp/` | Created at runtime, never committed: `runtime.cmd` (bootstrap cache), `environment.ok`/`.lock`, `bootstrap.lock`, `running/` (registry), `runs/<id>/` (per-run files: `launch.json`, `wrapper.json`, `ready`, `startup.json`, `result.json`, `traceback.json`, `bootstrap.log`, `stop-requested`; deleted by a launch, Stop or Setup when no instance is running and the folder is at least 5 minutes old), `diagnostics.log`. Safe to delete while the app is not running. |

### `B/` – entry points: the shortcut targets (short names keep the shortcut command line short) and `run.bat`

| File | Started by | Does |
| --- | --- | --- |
| `W.bat` | the main shortcut | `start_program.py` with a terminal |
| `N.bat` | `(no Terminal)` shortcut | `start_program.py` without a terminal |
| `Q.bat` | `Stop` shortcut | `stop_program.py` |
| `S.bat`, `M.bat` | Settings / Edit Code | `open_file.py` (the file from the current settings) |
| `L.bat`, `C.bat` | Logs / Crash Logs | `open_folder.py` (the folder from the current settings) |
| `B.bat` | Browser terminal | `scripts/actions/start_program.py` (mode `browser`) |
| `A.bat` | the `.cmd` files in `batch_shortcuts\` (`generate_batch_shortcuts_for_args_launch`) | Called without arguments: finds the launcher Python and sets the paths those files hand the user's arguments to, so they name no other launcher file. |
| `run.bat` | every script outside `DONT_CHANGE` (Setup, dev tools, icons) | `run.bat setup`, `icons`, `icons-help` or `dev <command>`: the matching tool. It and the other paths in `PROTECTED_PATHS` (`pyapp_settings.py`) keep their place; everything else in this folder can move between versions. |

### `scripts/bootstrap/` – before any Python is known

| File | Purpose |
| --- | --- |
| `run.bat` | Runs `%PYAPP_ENTRY_SCRIPT%` through `entrypoint.py` with the launcher Python; pauses on bootstrap failures. |
| `ensure_runtime.bat` | Creates `tmp\`, loads the cached uv/Python paths or calls `resolve_runtime.py`; sets `PYAPP_UV` and `PYAPP_PYTHON`. |
| `resolve_runtime.bat` | Gets any working uv and Python with tools built into Windows (`curl`, `tar`), then runs `resolve_runtime.py`. No PowerShell script, so policies that block those don't matter. |
| `resolve_runtime.py` | Reads the `[bootstrap]` settings, finds/installs uv and the project's Python, writes `tmp\runtime.cmd`. |

### `scripts/actions/` – entry tools (each has a `main()`, run by `entrypoint.py`)

| File | Purpose |
| --- | --- |
| `start_program.py` | Launch: settings, instance policy, environment, run folder, starts and waits for the watchdog. |
| `stop_program.py` | The Stop shortcut. |
| `setup.py` | Setup: banner, environment, shortcuts (project folder, Start Menu, Desktop), removal of stale ones. |
| `open_file.py`, `open_folder.py` | Fallbacks of the "open" shortcuts (resolve the target from the settings). |
| `start_without_launcher.py` | Not run by `entrypoint.py`: used by `Start without launcher.cmd` and `Start without launcher --LINUX.sh` in `code/pyapp/fallback_start`. Runs the main script directly after showing the script, Python, packages and their folders. Windows tries the app `.venv` before system Python; Linux uses `python_command` in the shell file or system Python on PATH, without inspecting the generated environment. The Linux entry accepts Windows separators in relative settings paths. Standard library only and independent of every other launcher file; a protected path. |
| `gen_icons.py` | Builds the `.ico` files in `code/pyapp/icons` from `icon.png` and the bundled overlays; asks per icon before replacing an `.ico` it did not make (`generated/auto_generated_icons.json`). |

### `scripts/runtime/` – the running app

| File | Purpose |
| --- | --- |
| `bg_watchdog.py` | Owns one run: job object, registry, console appearance, log, starts the wrapper, copies output, hands the outcome to `process_exit.py`. |
| `script_wrapper.py` | Runs inside the app Python: clean environment, `sys.argv` like `python main.py`, main-script folder first on `sys.path` followed by the code folder, logging and prefixes, runs `main.py`, writes the result and traceback report. |
| `_pyapp.py` | The protocol shared by wrapper and watchdog (exit codes, traceback reports). Imported in the app process as the top-level module `_pyapp`, a name that cannot shadow the app's modules. |
| `process_exit.py` | Completion handling per outcome; missing-package menu and restart. |
| `send_ctrl_c.py` | Helper that attaches to another console and sends Ctrl+C (graceful Stop of console apps). |

### `scripts/` – shared code

`scripts/desktop/` holds the Windows desktop integration (console window, taskbar, focus,
notifications, splash, shortcuts), `scripts/github/` what talks to or about GitHub (app workflows,
removing the template's own, the update check).

Files in [`scripts/standalone/`](scripts/standalone/README.md) work without the launcher: standard library only, no launcher
imports, other files of that folder only by relative import and named in the docstring (a test
enforces it), so they can be copied into other projects. Their launcher wiring lives in
the module that uses them.

| File | Purpose |
| --- | --- |
| `entrypoint.py` | Runs every tool with one error, exit-code and "Press Enter" policy (`fail_message`, `pause_on_success`). |
| `config.py` | Loads `developer_settings.py` (filling in defaults for missing settings), validates every setting (all problems at once, with allowed values), checks the `[bootstrap]` rules and edits settings in place (keeps comments and CRLF). |
| `errors.py` | `SettingsError`, `SetupError`, `LaunchCancelled`. |
| `diagnostics.py` | Records deliberately ignored errors in `tmp/diagnostics.log`. |
| `console_tools.py` | Message styles, prompts, console title/icon/colors/taskbar identity, minimize/foreground, opening files in the editor. |
| `launcher_ui.py` | Launcher-level appearance (settings colors), tracebacks of tools, log paths, Stop of running instances. |
| `banner.py` | Reads the banner font and prints the ASCII-art program name. |
| `traceback_render.py` | Turns traceback reports into colored or plain text. |
| `runtime_state.py` | The instance registry (one record per running copy), stop requests and graceful close, the app's clean environment, unique log names. |
| `instance_policy.py` | What to do when the app is already running (message boxes). |
| `settings_defaults.py` | Compare template settings in working files, the staged Git index or pushed commit tips without executing or modifying settings. |
| `app_api_support.py` | The machinery behind `app_api.py`: finding the app's window, the taskbar (ITaskbarList3), the restart helper, forwarded starts. Not part of the public contract. |
| `hidden_caches.py` | Gives `__pycache__`, `.ruff_cache`, `.pytest_cache` and `.mypy_cache` in the project root, `code`, `code/pyapp` and the test folders the hidden attribute; run by Setup, every start and after each run. |
| `import_finder.py` | `standalone/find_imports.py` with the launcher's defaults: the app's code folder (not `pyapp/`), the project environment, `data/import_to_package.txt`. |
| `desktop/terminal_window.py` | Native terminal alpha, caption buttons, always-on-top and supported close policies; identifies a dedicated WT window by a temporary random title. |
| `desktop/taskbar_status.py` | When the native terminal shows taskbar activity, green/red completion and attention flashing (from the settings), and the validated window-handle handoff. |
| `desktop/app_window_settings.py` | The app's own windows, as they appear (any GUI framework): the project icon and name instead of a default icon and title, the last window position, the title bar color; without a terminal also `start_minimized`/`start_maximized` on the first window and the taskbar animation. |
| `desktop/windows_focus.py` | Finds and activates the windows of a running instance. |
| `desktop/win_notifications.py` | Silent Windows toasts through a fixed PowerShell WinRT script, escaped plain-text XML, per-outcome switches/templates and blocked-notification diagnostics. Clicking opens the crash log or log; one tag, so a new toast replaces the last. |
| `desktop/shortcuts.py` | The launcher's shortcuts: which ones, their targets, icons and taskbar identity, the record of created shortcuts, removal of stale ones. |
| `desktop/batch_shortcuts.py` | Optional matching `.cmd` entry points with app arguments; preserves unrelated files. |
| `desktop/splash.py` | The launcher's side of the startup splash: when to show it, the icon (decided from the file's bytes, without decoding) and this start's line of `splash_screen_messages`; starts `standalone/splash.py` as its own process. |
| `github/app_workflows.py` | The GitHub Actions an app can switch on (`github_actions` in the settings); Setup copies them from `data/workflows/`. |
| `github/issues.py` | `issue_repository`: the app's GitHub repository (found in the git remote `origin` when empty) or issue form, and the address of a prefilled problem report or feature request. |
| `github/template_workflows.py` | Removes the template's own `.github/workflows/pyapp-template-*.yml` from an app, only when they are unchanged and alone. |
| `github/update_check.py` | `check_for_launcher_updates`: asks GitHub at most once a day for a newer launcher release and tells the developer in Setup and the developer menu; choices are stored in `tmp/update_check.json`, never in the settings. |
| `standalone/com_tools.py` | Minimal COM helpers with `ctypes` (GUIDs, property store, AppUserModelID). |
| `standalone/file_tools.py` | Cross-process `FileLock` (released by Windows after a crash), atomic JSON writes, safe folder removal (junction-aware), path helpers, file-name sanitizing. |
| `standalone/find_imports.py` | Offline import finder: scans a folder with `ast`, drops the standard library and local modules, maps imports to PyPI names (installed metadata, then a mapping, else a guess); imports guarded by `try/except ImportError` are optional. |
| `standalone/image_tools.py` | PNG checks and multi-size ICO generation through Windows' own WPF (no Pillow). |
| `standalone/processes.py` | Process identities safe against reused PIDs, process trees, job objects (Stop ends a whole job), tree termination without a job, interpreter-crash exit codes. |
| `standalone/power.py` | Per-thread system/display idle-timer requests, released at app completion. |
| `standalone/python_request.py` | `python_version` ranges and loose requests: what uv gets, what `.python-version` records, when the setting still matches it. |
| `standalone/shortcut_files.py` | Writes `.lnk` files via COM: target, arguments, icon, "Start in", window mode, AppUserModelID. |
| `standalone/splash.py` | The splash window: card, gradient title, loading bar and a turning glow in a per-pixel-alpha layered window (Tk and ctypes). |
| `standalone/clipboard.py` | Puts text on the Windows clipboard (the crash window's copy, `pyapp_api.report_issue`). |
| `standalone/leak_patterns.py` | Secrets and personal data in text, and text with them removed; shared by the leak check and issue reports. |
| `standalone/jump_list.py` | The tasks in a taskbar button's right-click menu (jump list) for one AppUserModelID, via COM. |
| `standalone/system_tray.py` | Minimize-to-tray for any window: tray icon, a notification on every minimize, Restore/Stop menu, Explorer recovery and icon cleanup. |
| `standalone/taskbar.py` | ITaskbarList3 progress states (running animation, full green/red, clear) and FlashWindowEx attention for any window. |
| `dev_tools/main.py` | Entry point of all dev tools: the command table, the menu, `NO_PAUSE`. |
| `dev_tools/compilation.py` | Managed-Python app syntax validation, explicit Nuitka build variants, owned-output cleanup. |
| `dev_tools/common.py` | Shared helpers of the dev tools (`confirm`, `prepare`, requirement names). |
| `dev_tools/packages.py` | add, remove, upgrade, sync, find imports, package terminal, export requirements. |
| `dev_tools/python_versions.py` | change_python, update_python. |
| `dev_tools/self_contained.py` | make_self_contained. |
| `dev_tools/housekeeping.py` | clean, remove_shortcuts, status, test. |
| `env/uv.py` | Which uv to use, its environment variables, running it. |
| `env/pythons.py` | Finding and installing Pythons with uv; `pyapp/generated/.python-version`. |
| `env/pyproject.py` | The generated `pyproject.toml`: render, parse, reconcile with `packages`. |
| `env/venv.py` | `ensure_environment()`, the fast-path stamp, building/re-linking `.venv`, lock and sync, Python switches, package actions, the package terminal. |

### Data, icons, tests

| Path | Purpose |
| --- | --- |
| `data/import_to_package.txt` | Import name → PyPI name for about 2,500 packages whose names differ; generated by `pyapp_tools/maintain/make_import_map.bat`. Your own pairs can be added at the end. |
| `pyapp_tools/` | Development tools for the launcher itself, `.bat` files whose code is in `pyapp_tools/src`: `checks` (the groups `check_all`, `check_quick`, `check_static`, `check_slow`, `check_compile`, each check in `checks/single` and the test groups in `checks/tests`), `inspect` (`get_startup_time`, `get_longest_paths`, `show_splash_screen`), `maintain` (`release`, `make_import_map`, `enable_git_hooks`, `ignore_local_environment_pins`) and the Git hooks; see `pyapp_tools/README.md`. The launcher never uses them. |
| `data/dev_settings_default.py` | The settings file this version ships with: defaults for settings a project's `developer_settings.py` lacks (see [Versions](#versions)). Read with `ast`, never imported. |
| `data/protected_baseline.json` | The `PROTECTED_*` lists of `pyapp_settings.py` as of the last release, saved by `pyapp_tools/release`. Until the next MAJOR version, `tests/src/test_template_contract.py` (also run before each commit) refuses to take an entry off. Do not edit by hand. |
| `data/fonts/` | Banner font, an original drawing made for this project (see [Licensing](#licensing)). |
| `data/readme_resources/` | Screenshots and images used by the project README. |
| `data/icons/` | Bundled default PNGs: the default base image (used when the project's `icon.png` in `code/pyapp/icons` is missing or unchanged) and the overlays. How to change the icons is in `code/pyapp/icons/README.md` (`run.bat icons-help` opens it). |
| `tests/` | Regression tests for this folder; the launchers (`run_*_tests.cmd`) are in `tests/`, the code in `tests/src`; see `tests/README.md`. |

## Versions

`LAUNCHER_VERSION` in `pyapp_settings.py` is the version of this folder. It follows
Semantic Versioning, and each part also says what an update takes:

| Part | Means | Update by |
| --- | --- | --- |
| **PATCH** (1.0.**1**) | bug fixes and minor improvements (wording, speed, small fixes of behavior) | replacing the `DONT_CHANGE` folder |
| **MINOR** (1.**1**.0) | new features, nothing breaks | replacing `DONT_CHANGE`; new optional files outside it (e.g. a new dev tool `.cmd`) may be copied |
| **MAJOR** (**2**.0.0) | something breaks (a setting renamed or removed, a file moved) | replacing `DONT_CHANGE` and following the steps in `CHANGELOG.md` |

New settings never break an update: when a project's `developer_settings.py` lacks a setting,
the launcher uses its value from `data/dev_settings_default.py` (a copy of the settings
file this version ships with) and says so once; expressions like `f"{program_name}"` use the
project's own values. The dev tools that change a setting add a missing one to the file. The
bootstrap's fallbacks in `resolve_runtime.py` are the same values (checked by the tests).

The newest heading in `CHANGELOG.md` names the same version (also checked by the tests);
releases are tagged `v<version>` on GitHub. Setup and the `status` dev tool show the version.

## Tests, linting and type checking

- `tests/` holds the regression tests (about 10 s, offline, standard library only):
  `code/pyapp/DONT_CHANGE/pyapp_tools/checks/tests/tests_all.bat`, or `python run_regressions.py` in
  `tests/src`; `tests_browser.bat` and the other `tests_<group>.bat` run one group of them. `test_windows.py`
  runs on Windows only. See `tests/README.md` for the groups and what each file covers.
- `ruff.toml` and `pyrefly.toml` apply to this folder only (the app's own code keeps the
  developer's settings). Run `ruff check`, `ruff format --check` and `pyrefly check` here; the
  `BLE001` permits catch-all excepts around cosmetic steps; other reviewed exceptions
  are documented beside narrow `noqa` directives, including Windows path behavior on Python 3.8.

Pyrefly uses its strict preset and targets Python 3.8. Existing overrides have
individual `missing-override-decorator` suppressions because `typing.override`
requires Python 3.12; the launcher keeps its standard-library-only runtime.

## Licensing

Everything here is MIT, including the banner font in `data/fonts`. The bundled xterm.js files in
`browser_terminal/web` are MIT as well, with their own copyright notice. See [LICENSE.md](LICENSE.md).
