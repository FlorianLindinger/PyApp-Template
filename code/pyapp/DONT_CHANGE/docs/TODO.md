# TODO

## Open questions

- More options for Git and GitHub? More ideas for hooks and workflows?
- How should new apps add their own hooks? A folder whose contents are detected and registered automatically?
- Is a check for newer GitHub Actions versions worth it?
- Does the modern Windows material (Mica) look normal?
- Can Task Manager show the app's name instead of "python"?
- Can the system tray notice be skipped after the window is restored again?
- Can the taskbar buttons stop appearing and disappearing so much during start?
- Can the GUI open at its remembered position directly instead of appearing elsewhere and then moving?
- Syncing generated files for apps: what was the point? Should the template tell apart files an app
  wants to share from local ones, and how would a developer know to sync them? Is it expected
  behavior, or confusing and more syncing than necessary?
- Does uv still link across different drives?
- Are the default settings good at the moment?
- Packages from `pyproject.toml`: allow it, or only copy them once into the settings and remove them there?
- `pre-commit` package?
- Splash screen: which version should it show, and where does it get it from?
- Crash prompt: "Enter = open the crash log" instead of close? A Windows message box on a crash
  that has to be confirmed, as an option?
- Codon compilation? PyInstaller support?
- PyPy and numba?
- Is feature parity between the start modes as complete as possible?
- How would the app create a shortcut to, e.g., a captures folder? A system to add shortcuts with
  the default icon.
- File associations: open supported file types directly in the app. Don't force VS Code: start .py
  files with their default app (or the Python exe?); maybe a setting for which program, and mention it.
- Add the package list to the crash report?
- All prints as Windows notifications, as an option?
- Another way to minimize to tray than replacing the minimize button?
- (Possibly from another project:) a text box with diameters, ellipticity, angle and fit error?

## Features

- `update_launcher` dev tool: download a release, first show what changed (CHANGELOG, new settings,
  which files change), swap `DONT_CHANGE` with a backup, run the checks; allow only minor and patch
  updates, refuse major versions. (The update check itself exists: `check_for_launcher_updates`.)
- API to reset the GUI's remembered position and size (all, or individual values).
- API for adding and removing packages, so an app can work with its venv (maybe not permanently).
- Execution timeout: stop a stalled run after a configurable duration.
- App update check as a setting for the people using an app (e.g. `app_update_repository =
  "you/your-app"`); `pyapp_api.check_for_update()` already exists.
- Clickable links in error reports: `path:line` to the failing line (per frame), and a link to open
  the main script (Windows Terminal; not possible in conhost?). Open on the line in VS Code /
  Notepad++ / PyCharm; setting for which program.
- PyPy readiness check: on `change-python` to PyPy, check cheaply whether every locked package has a
  PyPy wheel (or is pure Python) and warn before switching.
- Windows notification when the window is closed with X: not implemented (the watchdog dies with
  the console). Idea: catch the close signal, start the notification as its own process within
  Windows' ~5 s, new "closed" outcome with its own setting.
- Improve the Windows notification text for the tray.
- Taskbar thumbnail controls (buttons in the hover preview; possible via COM for the console window; high effort).
- Right-click menu of a shortcut: not possible for `.lnk` files without a shell extension.
- Add a README to `fallback_start`.

## Code and API review

- Check `app_api.py` and `main.py`; more API ideas? Move helpers to their own section in the API?
- Which features should `main.py` show off? Fix what is left in it.
- Minimize and flash don't seem to work.
- Review the developer settings: too long? Move niche settings below an "Advanced" line.
- A comment for the workspace VS Code settings.
- Naming conventions, comments and structure of code, objects and files should look professional.
- Ask AI for more ideas (even overkill), general improvements, robustness, speed, docstrings, more
  failure checks and error messages, code style.

## Browser terminal

- Reorder the buttons.
- "Open log" or "open log folder"? Maybe both.
- More feature ideas?
- Resource monitor: CPU, memory and disk usage, optionally warning above thresholds. Only if cheap
  or hidden by default.

## Compilation

- Linux: disable all Windows-only code by checking the OS; does it run with a global uv? Compile for
  macOS? Can long paths be a problem?
- Compile in a GitHub Action as proof of the exe's content?
- Faster repeated compiles?
- Unbuffered flag or other Nuitka flags needed? How to get faulthandler in compiled builds?
- Test each preset with a real build (no behavior tests yet).

## 1. Release validation and publishing

**Automated:** run `pyapp_tools/checks/check_all.bat` (the maximal test, including the slow tests, Python
3.8 and the newest, and a fresh clone).

**Manual tests that no automated test covers:**
- Click a Windows notification and its "Open log" / "Open crash log" buttons (only checked as XML
  that Windows accepted).
- A clean PC: Windows Sandbox (built into Windows 11 Pro; on Home use a VM) has no Python, uv or Git.
  Download the zip, run Setup, start every shortcut. Also a new app made from the template and
  first use by someone else.
- A user name with non-ASCII characters or a space, a project inside a OneDrive-synced Documents
  folder (Files On-Demand, file locks during sync), and a moved and a copied project folder.
- A company-locked PC if you can get one: PowerShell Constrained Language Mode or blocked script
  execution (the notification helper and the toast fail), AppLocker, a proxy that needs
  `use_system_certificates`.
- Windows 10 (claimed to work, untested), and SmartScreen's warning on a downloaded `.cmd`.
- Pin a shortcut to the taskbar, crash the app, check it stays on the pin; then move the folder,
  run Setup, re-pin.
- Silent crash while minimized (no earlier prints, then an exception): `bring_to_front_after_failure`
  restores the window.
- Setup, start twice (second start fast), Stop on the example window (closes by itself),
  Logs/Settings/Edit main.py shortcuts, the `status`, `change-python` and `make-self-contained` dev
  tools, a failing `main.py` (black window, traceback, "(no Terminal)" grouping).
- The developer settings' appearance.
- Every browser-terminal button: labels, icons, order, touchpad resizing.
- Every dev and launcher tool.
- Linux (WSL: the test suite, and "Start without launcher --LINUX.sh").
- Every error handling path (build errors into files), including no-terminal starts with a custom
  GUI and without a GUI.
- The Git report button.

**Before tagging:**
- Review all READMEs.
- Fix the cut-off home folder path in the "Before" row of `taskbar-comparison.png`.
- Reset `CHANGELOG.md`.
- Tag the release on GitHub (v1.0.0, semantic versioning), update the repository description and
  topics: python, windows, uv, launcher, python-launcher, desktop-app, template, project-template,
  shortcuts, crash-reporting, portable, tkinter, pyside6, no-compile, pyinstaller-alternative.

## 2. Documentation & READMEs

- Trim the README: move most of "Common settings" (taskbar, minimize-to-tray and notification
  paragraphs) to `docs/RUNTIME_OPTIONS.md`; cut the long "Building your app" paragraph about working
  folders and the second traceback image; trim the comparison table to about 10 rows.
- Flowcharts?
- Screenshots/GIF: shortcut icons, terminal appearance, taskbar grouping, colored traceback.
- Comparison image: launcher batch, terminal and Tkinter default icon and name, versus only my app
  on the taskbar.
- README mentions:
  - Workflows and tools; automatic package mapping for missing imports.
  - Why no compilation: code can't be inspected or changed, antivirus triggers, slow start, hard to
    share in Git, licensing, large files to transfer, slow first run when compiling on the user's PC.
  - No terminal needed for debug runs; log and crash log automatically.
  - Quick installation with uv compared to classic pip.
  - No Python or uv installation needed; fast Python version switch.
  - Robust against global Python changes (own installation and local venv).
  - Plug-and-play license and `.gitignore` rules.
  - Small launcher; portable folder (including the local venv).
  - Better tracebacks without the launcher's wrapper frames.
  - `settings.py` with a shortcut to it.
  - Automatic shortcuts, also on the desktop and in the Start Menu, with automatic icons; good icons
    from one PNG, including variants for the different shortcuts.
  - Name and icon change on success and failure (terminal), with their own icons.
  - As compatible as possible with restrictive company-managed Windows.
  - Deliberately short launcher names against the Windows path length limit in deep folders.
  - The icon on the opened terminal, which normally isn't possible when the terminal should stay
    open on a crash (shortcut to cmd).
  - Invisible background app with log, crash log and Stop button.
  - GUI windows grouped with the starter on the taskbar automatically; otherwise an app ID would
    have to be baked into the shortcut, which is not trivial.
  - "Fully reviewable code, no black box"; uv (shared cache, portable mode).

## Answered or done

- Example notification message: Setup registers the app with Windows, so notifications need Setup
  once, not Start Menu shortcuts. `main.py` no longer prints the old hint.
- `generated/splash_message_index.txt`: which `splash_screen_messages` line the next splash shows.
- `uv.lock` and `.python-version` in the template: `pyapp_tools/maintain/ignore_local_environment_pins.bat`
  hides them locally; apps made from the template still commit their own.
- Done: report problem / request feature (`pyapp_api.report_issue`, leak-cleaned log lines limited
  by `issue_log_lines`), the crash prompt's "report it on the issue page" option, the system tray
  in `main.py`, a shorter `main.py`, the Tkinter splash screen, the window title (`set_title`),
  graceful stop (`on_stop`) and the helper module (`pyapp_api`), taskbar progress and overlay badges
  (`set_progress`, `set_overlay`).
- `REVIEW.md`, referenced by older items, no longer exists.
