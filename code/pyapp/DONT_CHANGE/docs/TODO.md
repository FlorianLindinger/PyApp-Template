# TODO

ere's what I'd trim. The main README is 718 lines, and about a third of it is detail most readers never need. Biggest savings first; the line counts are rough.

Main README (README.md)

The three paragraphs under "Common settings" (~35 lines). They cover the minimize-to-tray behavior, taskbar indicators and notification internals: Explorer restarts, PowerShell escaping, which hosts are affected. Move them to docs/RUNTIME_OPTIONS.md and keep one sentence and a link. Your TODO plans the same.
The "Common settings" table itself (~40 rows → ~15). Keep the settings people actually change: instance_policy, the close and open-after-failure settings, use_classic_terminal, start_with_windows, logs, main_script_path, packages, taskbar_jump_list, restart_after_crash. The niche window settings (opacity, caption buttons, wrap_terminal_output, completion titles, sounds, notification texts) are all documented in developer_settings.py anyway. Link there.
The working-folder paragraph in "Building your app" (~15 lines). It's about user_settings_path, sys.path, use_shortcut_start_folder, the shortcuts' empty "Start in" field and shadowed imports. That's edge-case material; docs/RUNTIME_SETTINGS.md is the right home. Keep one line: "code is always on the import path, so import settings works from subfolders."
PyPy in "Python version" (~20 lines → 3). Keep "works, run change-python with pypy@3.11" and link to a PyPy section in the code/pyapp README. The four caveats (packages, version, speed, cleanup timing) can move with it.
The comparison table (27 → ~12 rows). Merge or drop rows: Python on the PC with admin rights; changing Python with shipping an update; pinning with the jump list; multiprocessing; tracebacks with crash behavior; disk space. Your TODO plans this trim too.
Duplicate feature paragraphs in "For the people using it". "A taskbar jump list", "One taskbar entry that knows the app" and the pinning row in the table say much the same; merge them into one paragraph. "Notifications without a Start Menu entry" is a technical detail; drop it from the pitch.
"Helpers instead of Windows API code" (~8 lines → 2). It's now redundant with the full pyapp_api table. One sentence and the link are enough.
The "Where uv, Python and the packages live" details block (~15 lines). These are advanced settings already explained in developer_settings.py. Move it to the code/pyapp README.
The second traceback image ("Readable tracebacks"). One image makes the point; your TODO says so too.
"Talking to the launcher" (~28 lines). The Qt logging paragraph is niche; move it to RUNTIME_OPTIONS. Also consider whether pyapp_api should offer these values as a function, so the environment-variable table can shrink.
Other READMEs

pyapp_tools/README.md. Two paragraphs about hook failure messages say the same thing (the first is above the tables, the second below). Keep one. The table rows for release and enable_git_hooks are very long; shorten them to what the tool does and put the details in each tool's docstring.
tests/README.md. The three paragraphs on window-probe internals (off-screen tool windows, WS_VISIBLE and topmost, tray lifecycle) are for whoever maintains those tests. Move them into comments in test_terminal_window.py and test_system_tray.py.
Launcher README (557 lines). It's the deep reference, so length is fine there. Its "Every file" table (~140 lines) partly repeats the step-by-step section above it. Check it once for duplicated sentences; don't cut it hard.
Expected result: the main README goes from about 718 to about 450 lines, with nothing lost; everything moved stays one link away.

Should I do some or all of these? Item 2 needs your choice of which settings stay in the short table. The rest are mechanical moves.

-

The cheap, effective fix is documentation plus stripping the download mark during Setup. Real code signing only pays off with an installer .exe, because a .cmd file can't carry a signature.

Where the warning comes from

The download mark: Windows marks files downloaded through a browser (the "Mark of the Web"). Unzipping with Explorer copies that mark to every extracted file.
The warning: double-clicking a marked .cmd then shows a warning, either "Windows protected your PC" (SmartScreen) or an "Open File – Security Warning" dialog.
Clones don't get it: a git clone sets no mark, so people who clone never see the warning.
After Setup it's mostly harmless: the shortcuts start conhost.exe with the batch file as an argument, and batch files calling each other aren't checked. In practice it bites on the first double-click of Setup - run first and after moving folder.cmd, and on the other .cmd files people double-click directly.
Unknown on Windows 11: with Smart App Control turned on, unsigned scripts may be blocked outright rather than warned about. I'm not sure how it treats .cmd files today; test that on a fresh Windows 11 install.
Option 1: document it. Cost: nothing. A short note in Quick start:

If Windows shows "Windows protected your PC" when you start Setup, click More info → Run anyway. To avoid it for every file: before unzipping, right-click the zip → Properties → tick Unblock → OK, then extract. Cloning with Git avoids it entirely.

Option 2: Setup removes the mark from the project's own files. Cost: a few lines.

The user has already decided to trust the folder by running Setup.
Setup could then clear the mark from the project's .cmd, .bat, .ps1 and .py files, with PowerShell's Unblock-File or by deleting the hidden Zone.Identifier data on each file directly in Python.
After that, the developer tools menu, icon regeneration and the fallback start no longer warn.
This lowers a Windows safety net for that folder, so I'd limit it to files inside the project and mention it in "What it changes on your PC".
Option 3: real code signing. Cost: money, effort, and only worthwhile for wide distribution.

Signing needs a signable file: Authenticode signs .exe, .msi, .ps1 and similar, but not .bat/.cmd. The template would need a signed entry point, for example a small signed Setup.exe, or an Inno Setup installer, which is signed as a normal .exe.
Certificates: OV code-signing certificates cost a few hundred euros or dollars a year. Since 2023 they come on a hardware token or a cloud signing service. Microsoft's Azure Trusted Signing is much cheaper, but at least originally it was limited to certain countries and needed identity verification. Check current availability for you.
A signature doesn't remove SmartScreen at once. The warning fades as the signed file builds reputation through downloads. EV certificates no longer skip that wait.
Since signing is only practical for an .exe, it only makes sense together with an installer .exe such as Inno Setup, if you go that route.
Recommendation: do options 1 and 2 now, and add a line to the release checklist to test a downloaded zip on a fresh Windows (Sandbox or VM), including Smart App Control. Leave signing until you build an installer and distribute to many people.

Should I add the Quick start note and the unblock step in Setup?

-

More dev tools you could add, best first:

make-installer: an Inno Setup installer from the self-contained folder or a compiled build. It goes with your SmartScreen and signing question.
unblock-files, or doing it in Setup: remove the download mark from the project's own files, as discussed.
doctor: one command that checks what usually goes wrong on a user's PC and suggests fixes. That covers path headroom, the download mark, whether PowerShell may run, whether notifications are allowed, Long Paths, antivirus scanning of the folder, and a proxy without use_system_certificates. status shows state but doesn't diagnose.
bump-version: set your app's version in one place and tag the commit. That works well with check_for_update.
new-app: turn a fresh copy of the template into your app in one step: name, icon, issue repository, and removing the template's own workflows and example files.
I'd start with 3 or 5. Both make the first hour with the template easier.

-

-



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

- Check if both tools folders are self explanatory names and well structured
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
